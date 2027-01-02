"""Who is counted, and in which group.

A group is a set of subjects from the first reading on. So a subject that is in two
groups that were joined counts once, and nobody is lost when two groups get the
same name.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from functools import partial
from itertools import pairwise
from typing import TYPE_CHECKING, Any

import numpy as np

from ._data import (
    Codes,
    Data,
    Found,
    Mask,
    as_code,
    as_list,
    can_meet,
    plain,
    same_value,
    text_of,
)
from ._errors import InputError, nearest
from ._multiples import is_multiple
from ._names import in_text, is_code
from ._patterns import fitting, is_pattern

if TYPE_CHECKING:
    from ._ask import Ask

SINGLE, JOINED, TOTAL = "single", "joined", "total"
NO_VALUE = "Missing"
"""The name of the empty values."""


@dataclass(frozen=True)
class Level:
    """One name in a table, and the values of the data that it stands for."""

    label: str
    hits: Mask
    """For each different value of the variable; the last one is "no value"."""
    codes: Codes
    said: Any = None
    """What ``levels=`` names for it: a value, a list, or a rule. A month in a variable
    of dates is a rule."""

    @property
    def mask(self) -> Mask:
        """The rows of the data."""
        out: Mask = self.hits[self.codes]
        return out

    def __getitem__(self, rows: Any) -> Mask:
        """Do these rows have it? ``mask`` holds all rows, and this only those."""
        out: Mask = self.hits[self.codes[rows]]
        return out


def natural(value: Any) -> list[tuple[int, float, str]]:
    """Sort as people do: ``<65`` before ``65``, ``Week 4`` before ``Week 12``."""
    text = str(value)
    sign = -1 if text[:1] in "<≤" else 1 if text[:1] in ">≥" else 0
    bare = text.lstrip("<>=≤≥ ") if sign else text
    out: list[tuple[int, float, str]] = []
    for part in re.split(r"(\d+(?:\.\d+)?)", bare):
        if part and part[0].isdigit():
            out += [(0, float(part), ""), (0, sign, "")]
        elif part:
            out.append((1, 0.0, part.casefold()))
    return [*out, (2, 0.0, text)]


def levels_of(
    data: Data, name: str, levels: Mapping[str, Any] | None = None
) -> list[Level]:
    """The names of a variable in order.

    First what ``levels=`` says; then the order that the variable itself has; then a
    number variable with the same name and N or NUM; then from A to Z.
    """
    said = (levels or {}).get(name)
    if said is None:
        return _read_levels(data, name, levels)
    known = _as_key(said)
    if name not in data.classes or data.classes[name][0] != known:
        data.classes[name] = known, _read_levels(data, name, levels)
    return [*data.classes[name][1]]


def _as_key(want: Any) -> Any:
    """What ``levels=`` says, to see if it is the same as before."""
    if isinstance(want, Mapping):
        return tuple((str(text), _as_key(one)) for text, one in want.items())
    if isinstance(want, list | tuple | set | frozenset):
        return type(want), tuple(map(_as_key, want))
    return type(want), repr(want)


def _read_levels(
    data: Data, name: str, levels: Mapping[str, Any] | None
) -> list[Level]:
    codes, values = data.codes(name, "levels=")
    want = with_classes(name, (levels or {}).get(name))
    if isinstance(want, str):
        want = order_from([data], name, want)
    found = isinstance(want, Found)
    turned: Mapping[Any, Any] = {}
    spots = {v: i for i, v in enumerate(values)} if want is None else None
    if want is None:
        want = [*_own_levels(data, name, [*values, *data.unseen(name)]).items()]
    elif isinstance(want, Mapping):
        _check_no_dictionary(name, want)
        turned = want
        want = [(str(k), v) for k, v in want.items()]
    elif isinstance(want, list | tuple):
        want = _with_names(want)
    else:
        raise InputError(
            f"levels=: write a list for {name}, or a dictionary with your text first: "
            f'{{"{name}": {{"Women": "F", "Men": "M"}}}}.'
        )
    if not want and name in (levels or {}):
        raise InputError(f"levels=: the list for {name} is empty.")
    out = []
    want = want if found or spots else _each_moment(want)
    listed: set[str] = set()
    if spots is None:
        for _, meant in want:
            own = isinstance(meant, list | tuple | set | frozenset)
            listed |= {text_of(one) for one in (meant if own else [meant])}
    for label, meant in want:
        several = isinstance(meant, list | tuple | set | frozenset)
        hits = np.zeros(len(values) + 1, bool)
        own = found or isinstance(meant, Found)
        said = meant if spots is None else None
        if spots is None and not own:
            said = [data.in_full(name, plain(one)) for one in as_list(meant)]
            said = said if several else said[0]
        if spots is None:
            keep = None if own else data.without(name, meant, "levels=")
            hits = hits if keep is None else keep
            meant = meant if keep is None else []
            several |= keep is not None
        for one in meant if several else [meant]:
            if spots is None:
                hits |= data._hits(
                    name, plain(one), values, "levels=", quiet=True,
                    so="its row shows 0", listed=listed, own=own,
                )  # fmt: skip
            elif one in spots:  # its own values, so there is nothing to search
                hits[spots[one]] = True
        out.append(Level(label, hits, codes, said))
    if turned and not any(one.hits.any() for one in out):
        _check_not_turned(name, turned, values)
    if turned and not _renumbered(out, values):
        for one, (_, meant) in zip(out, want, strict=True):
            _check_own_value(name, one, meant, values)
    names = [one.label for one in out]
    if len(set(names)) < len(names):
        twice = next(n for n in names if names.count(n) > 1)
        raise InputError(
            f"levels=: {twice!r} is listed twice for {name}. To join two values write "
            f"{{{twice!r}: [first, second]}}."
        )
    return out


def _each_moment(want: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
    """A `datetime` at midnight means its day, but not beside one with a clock time.

    Then the list has moments, and 08:30 of this day would count twice.
    """
    def is_time(one: Any) -> bool:
        return isinstance(one, dt.datetime) and one.tzinfo is None

    given = [[plain(one) for one in as_list(meant)] for _, meant in want]
    if not any(is_time(x) and x.time() != dt.time() for one in given for x in one):
        return want
    return [(label, [x.isoformat() if is_time(x) else x for x in one])
            for (label, _), one in zip(want, given, strict=True)]  # fmt: skip


def _own_levels(data: Data, name: str, values: list[Any]) -> dict[str, list[Any]]:
    """By name of a level the values of the data, in order, without ``levels=``."""
    if data.is_yes_no(name):
        return {"Yes": [True], "No": [False]}
    out: dict[str, list[Any]] = {}
    for value in _order(data, name, values):  # "1" and 1, or "A" and "A ", are one
        out.setdefault(text_of(value), []).append(value)
    return out


def values_by_level(data: Data, name: str) -> dict[str, list[Any]]:
    """The values of the data that each level of a variable stands for."""
    values = data.codes(name, "levels=")[1]
    spots = {v: i for i, v in enumerate(values)}
    return {
        label: Found(sorted((v for v in many if v in spots), key=spots.__getitem__))
        for label, many in _own_levels(data, name, values).items()
    }


def _with_names(values: Sequence[Any]) -> list[tuple[str, Any]]:
    """The values of a list with their own texts. ``None`` is called "Missing"."""
    texts = {text_of(v) for v in values if plain(v) is not None}
    empty = NO_VALUE if NO_VALUE not in texts else f"{NO_VALUE} value"
    return [(empty if plain(v) is None else text_of(v), v) for v in values]


def with_classes(name: str, want: Any) -> Any:
    """``["5 mg", {"Any dose": "!=Placebo"}]`` as one dictionary, in the same order.

    A list names values by their own texts, and a dictionary in it adds classes.
    """
    if not isinstance(want, list | tuple):
        return want
    for one in want:
        if isinstance(one, list | tuple | set | frozenset):
            raise InputError(
                f"levels=: the class {[*one]!r} of {name} needs a text. Write a "
                f'dictionary: {{"<your text>": {[*one]!r}}}.'
            )
    if not any(isinstance(one, Mapping) for one in want):
        return want
    named = iter(_with_names([v for v in want if not isinstance(v, Mapping)]))
    out: dict[str, Any] = {}
    for one in want:
        for text, meant in one.items() if isinstance(one, Mapping) else [next(named)]:
            if str(text) in out:
                raise InputError(
                    f"levels=: {str(text)!r} is listed twice for {name}. Write another "
                    "text for one of them."
                )
            out[str(text)] = meant
    return out


def _check_no_dictionary(name: str, want: Mapping[Any, Any]) -> None:
    for label, meant in want.items():
        if any(isinstance(one, Mapping) for one in as_list(meant)):
            raise InputError(
                f"levels=: for {str(label)!r} of {name} write a value, a list or a "
                "rule such as '>=65', not a dictionary."
            )


def order_from(frames: Sequence[Data], name: str, said: str) -> list[Any]:
    """``levels={"AVISIT": "AVISITN"}``: the values, sorted by another variable."""
    for column in (name, said):
        if not any(column in data.names for data in frames):
            known = dict.fromkeys(n for data in frames for n in data.names)
            raise InputError(
                f"levels=: write a list for {name}, or a dictionary with your text "
                f'first: {{"{name}": {{"Women": "F", "Men": "M"}}}}. Another variable '
                f"can sort it too, but there is no variable {column!r}. "
                f"{nearest(column, known)}"
            )
    data = next((d for d in frames if {name, said} <= {*d.names}), None)
    if data is None:
        raise InputError(
            f"levels=: {name} and {said} must stand in the same data frame."
        )
    codes, values = data.codes(name)
    order, numbers = data.codes(said)
    found: dict[Any, set[Any]] = {}
    for i, j in {*zip(codes.tolist(), order.tolist(), strict=True)}:
        if i >= 0:
            found.setdefault(values[i], set()).add(numbers[j] if j >= 0 else None)
    for value, own in found.items():
        if len(own) != 1 or own == {None}:
            what = "no value" if own == {None} else f"{len(own)} values"
            raise InputError(
                f"levels=: {value!r} of {name} has {what} in {said}, so its place "
                f"is not clear. Write a list: levels={{{name!r}: [...]}}."
            )
    places = {value: next(iter(own)) for value, own in found.items()}
    if all(isinstance(place, int | float) for place in places.values()):
        return Found(sorted(places, key=lambda v: (places[v], natural(v))))
    return Found(sorted(places, key=lambda v: natural(places[v])))


def _check_not_turned(name: str, want: Mapping[Any, Any], values: list[Any]) -> None:
    """``{"F": "Women"}`` in place of ``{"Women": "F"}`` would count nobody."""
    if any(same_value(v, plain(k)) for v in values for k in want):
        right = {v: k for k, v in want.items() if isinstance(v, str | int | float)}
        raise InputError(
            f"levels=: no value of {name} fits. In the dictionary your text stands "
            f"first, then the value of the data: {{{name!r}: {right}}}."
        )


def _renumbered(levels: Sequence[Level], values: list[Any]) -> bool:
    """``{"2": 1, "3": 2}``: periods counted from another start, in the same order."""
    if not all(isinstance(v, int | float) and not isinstance(v, bool) for v in values):
        return False
    try:
        pairs = [(float(one.label), v) for one in levels
                 for v, hit in zip(values, one.hits, strict=False) if hit]  # fmt: skip
    except ValueError:  # a text such as "High"
        return False
    pairs.sort()
    return all(a[0] == b[0] or a[1] < b[1] for a, b in pairwise(pairs))


def _check_own_value(name: str, level: Level, meant: Any, values: list[Any]) -> None:
    """``{"Male": "Female"}``: a text that is another value of the data misleads.

    A value that these data do not have is no error: one dictionary can serve several
    tables. But its text must not be a value that they do have.
    """
    own = level.label
    said = own.strip().casefold()
    same = [  # "Yes" and "No" are our words, not values of the data
        i for i, one in enumerate(values)
        if not isinstance(one, bool) and text_of(one).casefold() == said
    ]  # fmt: skip
    if not same or level.hits[same].any():
        return
    if not level.hits.any() and isinstance(meant, list | tuple | set | frozenset):
        none = "has neither" if len(meant) == 2 else "has none of them"
        raise InputError(
            f"levels=: {own!r} holds {' and '.join(map(repr, meant))}, and {name} "
            f"{none}. But {own!r} is a value of {name} itself. Add {own!r} to the "
            "list, or write another text."
        )
    if not level.hits.any():
        raise InputError(
            f"levels=: {own!r} holds {meant!r}, which is not in {name}. Your text "
            "stands first, then the value of the data: "
            f"{{{name!r}: {{{text_of(meant)!r}: {own!r}}}}}."
        )
    raise InputError(
        f"levels=: {own!r} is a value of {name} itself, and you give this text to "
        f"another value, so its numbers would be read as those of {own!r}. Write a "
        f"text that is no value of {name}."
    )


def _order(data: Data, name: str, values: list[Any]) -> list[Any]:
    declared = data.declared(name)
    if declared is not None:
        return [v for v in declared if v is not None]
    values = [v for v in data.categories(name) or values if v is not None]
    if all(isinstance(v, int | float) for v in values):
        return sorted(values)
    pairs = data.partner(name)
    if pairs is not None:
        known = sorted(pairs, key=lambda v: (pairs[v], natural(v)))
        return known + [v for v in values if v not in pairs]
    return sorted(values, key=natural)


def unfit(
    said: Mapping[str, Any] | None, levels: Mapping[str, Any], frames: Sequence[Data]
) -> Iterator[tuple[str, str]]:
    """Variables that only a pattern of ``levels=`` names, and that hold no such value.

    ``said``: what the user wrote. ``levels``: the same, with a place for each variable.
    """
    names = [*dict.fromkeys(name for data in frames for name in data.names)]
    patterns = [key for key in said or {} if is_pattern(key, names)]
    for name in names if patterns else ():
        pattern = next((x for x in patterns if fitting(x, [name])), None)
        want = levels.get(name)
        if pattern is None or name in (said or {}) or isinstance(want, str | None):
            continue
        each = want.values() if isinstance(want, Mapping) else want
        if any(is_multiple(x) for one in each for x in as_list(one)):
            continue  # the limit says what it needs
        full = [data.part_of or data for data in frames if name in data.names]
        held = [x for data in full for x in data.codes(name)[1]]
        if held and not any(
            level.hits[:-1].any() for data in full
            for level in levels_of(data, name, {name: want})
        ):  # fmt: skip
            shown = sorted(dict.fromkeys(map(as_code, held)), key=natural)
            yield name, (
                f"levels=: the pattern {pattern!r} also fits {name}, and {name} holds "
                f"none of these values, but {', '.join(shown[:5])}"
                f"{', ...' * (len(shown) > 5)}. Write a pattern that fits only the "
                "variables that you mean, or write their names."
            )


def unnamed(data: Data, name: str, levels: Sequence[Level]) -> Mask:
    """Rows with a value that no level names."""
    codes, values = data.codes(name)
    known = np.zeros(len(values) + 1, bool)
    for one in levels:
        known |= one.hits
    out: Mask = (codes >= 0) & ~known[codes]
    return out


def spelled_apart(
    column: tuple[Codes, list[Any]], label: str, rows: Mask, unit: str = "",
    hit: Callable[[], Mask] | None = None, of: Codes | None = None,
) -> Iterator[str]:  # fmt: skip
    """The note on ``F`` and ``f``, which count as different values.

    ``hit``: the rows that meet a condition. Then only a word that the condition takes
    in one way, and leaves out in another, needs a note. ``of``: the subjects.
    """
    codes, values = column
    words: dict[str, dict[str, list[int]]] = {}
    for i, value in enumerate(values):
        if isinstance(value, str):
            own = words.setdefault(" ".join(value.split()).casefold(), {})
            own.setdefault(text_of(value), []).append(i)
    said = []
    for ways in (own for own in words.values() if len(own) > 1):
        place = {text: rows & np.isin(codes, own) for text, own in ways.items()}
        here = [text for text, own in place.items() if own.any()]
        if len(here) < 2:
            continue
        if hit is None:
            said.append(f"{_quoted(here)} count as different values")
            continue
        yes = [text for text in here if (place[text] & hit()).any()]
        no = [text for text in here if text not in yes]
        if yes and no:
            out = np.any([place[text] for text in no], axis=0)
            count = int(out.sum()) if of is None else len(np.unique(of[out]))
            said.append(
                f"{_quoted(yes)} count{'s' * (len(yes) == 1)}, and {_quoted(no)} "
                f"({many(count, unit)}) {'does' if len(no) == 1 else 'do'} not"
            )
    if said:
        more = f" The same for {many(len(said) - 3, 'more word')}."
        yield f"{label}: {'; '.join(said[:3])}.{more * (len(said) > 3)}"


def _quoted(texts: Sequence[str]) -> str:
    return " and ".join(f'"{text}"' for text in texts)


def not_counted(
    data: Data, name: str, want: Any, count: int, unit: str, label: str
) -> str:
    """The note on those who have a value, but not the limit beside it."""
    limits = " or ".join(map(data.label, data.limits_of(name, want)))
    is_ = "is" if count == 1 else "are"
    return f"{label}: {many(count, unit)} without {limits} {is_} not counted."


def contains(a: Mask, b: Mask) -> bool:
    return not (b & ~a).any()


def are_apart(levels: Sequence[Level]) -> bool:
    """Does each value belong to one level? So it is without classes."""
    often = np.zeros(len(levels[0].hits) if levels else 0, int)
    for one in levels:
        often += one.hits
    return not (often > 1).any()


def kinds_of(levels: Sequence[Level]) -> list[tuple[str, tuple[str, ...]]]:
    """A class that contains other ones, such as "Any dose", is no group of its own."""
    if are_apart(levels):
        return [(SINGLE, (one.label,)) for one in levels]
    out = []
    for one in levels:
        inside = tuple(
            other.label
            for other in levels
            if other is not one
            and other.hits.any()
            and contains(one.hits, other.hits)
            and one.hits.sum() > other.hits.sum()
        )
        out.append((JOINED, inside) if inside else (SINGLE, (one.label,)))
    return out


def only_in_broad(levels: Sequence[Level]) -> Mask:
    """The values that print only inside a class around other ones, like "Any dose".

    With "5 mg" and "Any dose" beside placebo, a new dose of 160 mg has no place of its
    own, and the reader must know of it: single values stand inside the class and
    outside, so the columns look like a list of them all. "Any grade", "Grade 3-4" and
    "Grade 5" have no single value outside. There the class is broad on purpose.
    """
    out = np.zeros(len(levels[0].hits) if levels else 0, bool)
    if are_apart(levels) and all(one.hits.any() for one in levels):
        return out  # No class stands around another. Thousands of terms need this.
    for broad in levels:
        inside = [one for one in levels if one is not broad and _is_inside(one, broad)]
        if any(map(_is_one, inside)) and _leaves_out_one(broad, levels):
            out |= broad.hits & ~np.any([one.hits for one in inside], axis=0)
    out[-1:] = False
    return out


def _is_inside(one: Level, broad: Level) -> bool:
    if one.hits.any():
        smaller = bool(one.hits.sum() < broad.hits.sum())
        return smaller and contains(broad.hits, one.hits)
    return _is_one(one) and broad.said is not None and can_meet(one.said, broad.said)


def _is_one(level: Level) -> bool:
    """Does the user name one value for it, and no list or rule?"""
    said = plain(level.said)
    return not (said is None or isinstance(said, list | tuple | set | frozenset)) and (
        text_of(said).lstrip()[:1] not in tuple("<>=!≤≥")
    )


def _leaves_out_one(broad: Level, levels: Sequence[Level]) -> bool:
    """Is there a single value outside: another level, or the one of "!=Placebo"?"""
    rules = [str(one).lstrip() for one in as_list(broad.said)]
    return any(one[:2] == "!=" and one[2:].strip() for one in rules) or any(
        _is_one(one) and not _is_inside(one, broad) for one in levels
    )


def many(count: int, what: str) -> str:
    """``"1 subject"``, ``"2 subjects"``."""
    return f"{count} {what}{'' if count == 1 else 's'}"


def not_shown(
    ask: Ask, name: str, levels: Sequence[Level], rows: Mask, label: str,
    section: str = "", also: Mask | None = None,
) -> str | None:  # fmt: skip
    """The note for values that ``levels=`` does not name.

    ``row group``: the block of the table that the rows are in. ``also``: rows with a
    value that it names only below another row.
    """
    data = ask.data
    codes, _ = data.codes(name)
    other = rows & (unnamed(data, name, levels) | only_in_broad(levels)[codes])
    if also is not None:
        other = other | (rows & also)
    if not other.any():
        return None
    where = f" ({section})" if section else ""
    return _another(data, name, other, ask.who(other, records=True), label, where)


def _another(
    data: Data, name: str, rows: Mask, count: str, label: str, where: str = ""
) -> str:
    """The note, for example "... 18 subjects with another value of Dose (160 mg)."."""
    codes, values = data.codes(name)
    found = sorted({text_of(values[c]) for c in np.unique(codes[rows])}, key=natural)
    if data.is_number(name):  # nobody reads the values of a measurement here
        found = [f"{float(x):.4g}" for x in found] if len(found) <= 5 else []
    what = ", ".join(found[:3]) + ", ..." * (len(found) > 3)
    what = f" ({what})" if what else ""
    return f"Not shown{where}: {count} with another value of {in_text(label)}{what}."


def in_a_class(
    data: Data, name: str, levels: Sequence[Level], who: Callable[[Mask], str | None]
) -> Iterator[str]:
    """The note for a treatment that stands only inside "Any dose".

    ``who``: these rows in words, ``"18 subjects"``, or None if nobody is in the figure.
    """
    rows = only_in_broad(levels)[data.codes(name)[0]]
    if rows.any() and (count := who(rows)):
        yield _another(data, name, rows, count, data.label(name))


def _check_words(levels: Any, total: Any) -> None:
    if levels is not None and not isinstance(levels, Mapping):
        raise InputError('levels=: write {"sex": ["female", "male"]}.')
    if not isinstance(total, bool | str) or total == "":
        raise InputError(f"total=: write True, or the label as text, not {total!r}.")


@dataclass(frozen=True)
class Group:
    """One column of the table."""

    names: tuple[str, ...]
    """From the outer heading to the inner one."""
    kind: str
    members: Mask
    """For each subject."""
    parts: tuple[str, ...] = ()
    """The groups of the data that it consists of."""

    @property
    def key(self) -> str:
        return " | ".join(self.names)

    @property
    def count(self) -> int:
        return int(self.members.sum())


class People:
    """The subjects: their number, their groups, and how other tables find them."""

    single = False
    """Do they come from ``ts.table(data)``, without ``ts.subject_data``?"""
    counts_rows = False
    """``count_rows=True``: are they rows, such as events, and no persons?"""

    def __init__(
        self,
        table: Data,
        *,
        id: str | None = None,
        by: str | Sequence[str] | None = None,
        where: Mapping[str, Any] | None = None,
        also: Mapping[str, Any] | None = None,
        levels: Mapping[str, Any] | None = None,
        total: bool | str = False,
    ) -> None:
        self.id = id
        self.by = [by] if isinstance(by, str) else [*(by or ())]
        if len(self.by) > 2:
            raise InputError("by=: at most two variables, the outer one first.")
        if len(set(self.by)) < len(self.by):
            raise InputError(f"by=: {self.by[0]} is listed twice.")
        _check_words(levels, total)
        for one in self.by:
            table.need(one, "by=")
        if id is not None:
            table.need(id, "id=")
        self.everybody = table
        self.where = where or {}
        keep = table.where(where, tell=False) & table.where(also, tell=False)
        self.left_out = [*self._left_out({**self.where, **(also or {})})]
        """The notes on subjects who do not count: no limit, or ``f`` in place of F."""
        self.notes: list[str] = [*self.left_out]
        self.table = table.keep(keep)
        if where and self.table is not table:
            self.table.before = (table, where)
        self.levels = dict(levels or {})
        self._index(id)
        self.groups = self._make_groups(total)

    # ---- subjects

    def _left_out(self, rules: Mapping[str, Any]) -> Iterator[str]:
        table, id = self.everybody, self.id
        for name, want in rules.items():
            rest = {k: v for k, v in rules.items() if k != name}
            others = table.where(rest, tell=False)
            ids = np.arange(table.count) if id is None else table.codes(id)[0]
            yield from spelled_apart(
                table.codes(name), table.label(name), others, "subject",
                partial(table.where, {name: want}, tell=False), ids,
            )  # fmt: skip
            if (lost := table.without_limit(name, want)) is None:
                continue
            lost &= others
            if count := len(np.unique(ids[lost])):
                yield not_counted(
                    table, name, want, count, "subject", table.label(name)
                )

    def _index(self, id: str | None) -> None:
        if id is None:
            self.subject = np.arange(self.table.count)
            self.count = self.table.count
            self.position: dict[Any, int] = {}
            return
        codes, values = self.table.codes(id, "id=")
        if (codes < 0).any():
            raise InputError(
                f"id=: {id} is empty in {many(int((codes < 0).sum()), 'row')} of the "
                "subjects."
            )
        self.subject, self.count = codes, len(values)
        self.position = {v: i for i, v in enumerate(values)}

    @property
    def twice(self) -> bool:
        """Does a subject have more than one row?"""
        return self.count < self.table.count

    def check_one_row(self) -> None:
        """For `ts.subject_data`: one row for each subject."""
        if not self.twice:
            return
        codes, ids = self.table.codes(str(self.id))
        often = np.bincount(codes[codes >= 0]) > 1
        more = sorted(str(ids[i]) for i in np.flatnonzero(often))
        raise InputError(
            f"The data must have one row for each subject, but {len(more)} "
            f"{'has' if len(more) == 1 else 'have'} more: {', '.join(more[:3])}"
            f"{', ...' if len(more) > 3 else ''}. Keep one row for each {self.id}. "
            "If each subject had several treatments one after the other, write "
            "crossover=True."
        )

    def have_one(self, name: str) -> bool:
        """Has every subject one value of this variable?"""
        if name not in self.table.names:
            return False
        if not self.twice:
            return True
        pairs = np.stack([self.subject, self.table.codes(name)[0]])
        return len(np.unique(pairs, axis=1).T) == len(np.unique(self.subject))

    def values_for(self, subject: Codes, name: str) -> list[Any]:
        """The value of these subjects in a variable where each has one. -1 has none."""
        known = dict(zip(self.subject.tolist(), self.table.values(name), strict=True))
        return [known.get(one) for one in subject.tolist()]

    # ---- groups

    def _make_groups(self, total: bool | str) -> list[Group]:
        everybody = np.ones(self.count, bool)
        if not self.by:
            return [Group(("All",), TOTAL, everybody)]
        self.by_levels = [levels_of(self.table, b, self.levels) for b in self.by]
        for name, levels in zip(self.by, self.by_levels, strict=True):
            other = self._members(unnamed(self.table, name, levels))
            none = self._members(self.table.codes(name)[0] < 0)
            shown = np.zeros(self.count, bool)
            for one in levels:
                shown |= self._members(one.mask)
            if self.count and not shown.any() and not other.any():
                raise InputError(f"by=: {name} is empty for all subjects.")
            label = in_text(self.table.label(name))
            words = (f"with another value of {label}", f"with missing {label}")
            if is_code(self.table, name):
                words = ("in other groups", "without a group")
            for lost, what in zip((other, none & ~other), words, strict=True):
                if gone := int((lost & ~shown).sum()):
                    self.notes.append(f"Excluded: {many(gone, 'subject')} {what}.")
            self.notes += in_a_class(
                self.table, name, levels,
                lambda rows: many(int(self._members(rows).sum()), "subject"),
            )  # fmt: skip
        kinds = [kinds_of(levels) for levels in self.by_levels]
        outer: list[tuple[str, str, Mask, tuple[str, ...]]] = [
            (one.label, kind, one.mask, inside)
            for one, (kind, inside) in zip(self.by_levels[0], kinds[0], strict=True)
        ]
        if self.twice:
            self.moving = [
                name
                for name, own in zip(self.by, self.by_levels, strict=True)
                if self._in_two(unnamed(self.table, name, own), own).any()
            ]
        known = {label: mask for label, _, mask, _ in outer}
        if total:
            label = total if isinstance(total, str) else "Total"
            if label in known:
                raise InputError(
                    f"total=: there is already a group {label!r}. "
                    "Write another name: total='All'."
                )
            anybody = np.zeros(self.table.count, bool)
            for mask in known.values():
                anybody |= mask
            outer.append((label, TOTAL, anybody, tuple(known)))
        if not outer:
            raise InputError(
                f"by=: nobody is left to count, so {self.by[0]} has no groups. For an "
                "empty table name them in levels=."
            )
        if len(self.by) == 1:
            return [
                Group((label,), kind, self._members(mask), parts)
                for label, kind, mask, parts in outer
            ]
        # Both values stand in one row: period 1 with 50 mg, not period 1 and, in
        # another period, 50 mg
        return [
            Group((label, one.label), kind if own == SINGLE else own,
                  self._members(mask & one.mask), parts)
            for label, kind, mask, parts in outer
            for one, (own, _) in zip(self.by_levels[1], kinds[1], strict=True)
        ]  # fmt: skip

    def _in_two(self, other: Mask, levels: Sequence[Level]) -> Mask:
        """The subjects with two values. ``other``: rows whose value is not named."""
        each = [self._members(rows) for rows in (*(o.mask for o in levels), other)]
        out: Mask = np.sum(each, axis=0) > 1
        return out

    moving: Sequence[str] = ()
    """The variables of ``by=`` with two values for a subject, as in a crossover."""

    before: People | None = None
    """The same subjects as ``ts.subject_data`` has them, if this call regroups them."""

    @property
    def places(self) -> dict[str, int]:
        """The place of each group among all groups of the data, by its heading.

        Figures take the color from it. So a group keeps its color when ``where=`` or
        ``levels=`` leaves another one out.
        """
        names = [", ".join(g.names) for g in self.groups]
        if self.before is not None and {*names} <= {*(old := self.before.places)}:
            return old
        order = [self._order(name) for name in self.by]
        out = {}
        for g, name in zip(self.groups, names, strict=True):
            place = 0
            for own, label in zip(order, g.names, strict=False):
                own.setdefault(label, max(own.values(), default=-1) + 1)
                place = place * len(own) + own[label]
            out[name] = place
        return out

    def _order(self, name: str) -> dict[str, int]:
        """The levels of a variable in the whole table. The user's own order wins."""
        known = levels_of(self.everybody, name)
        said = levels_of(self.everybody, name, self.levels)
        at = [[i for i, k in enumerate(known) if (k.hits & v.hits).any()] for v in said]
        firsts = [i[0] if i else -1 for i in at]
        if firsts and firsts[0] >= 0 and firsts == sorted({*firsts}):
            return {v.label: i for v, i in zip(said, firsts, strict=True)}
        return {v.label: i for i, v in enumerate(said)}

    def _members(self, rows: Mask) -> Mask:
        out = np.zeros(self.count, bool)
        out[self.subject[rows]] = True
        return out

    def only(self, subjects: Mask) -> People:
        """The same groups, with a part of the subjects."""
        new = object.__new__(People)
        new.__dict__.update(self.__dict__)
        new.groups = [replace(g, members=g.members & subjects) for g in self.groups]
        return new

    def named(self, labels: Mapping[str, str]) -> People:
        """The same groups, with other names for the columns."""
        new = object.__new__(People)
        new.__dict__.update(self.__dict__)
        new.table = copy(self.table)
        new.table.labels = {**self.table.labels, **labels}
        return new

    def group(self, heading: str) -> Group:
        """The group that ``reference=`` of a figure names, as the figure writes it."""
        known = {", ".join(g.names): g for g in self.groups}
        if heading not in known:
            raise InputError(
                f"reference=: there is no group {heading!r}. "
                + nearest(heading, known, "The groups are")
            )
        return known[heading]

    # ---- rows of another table

    def rows(self, data: Data, id: str | None = None) -> Rows:
        """Find the subject and the groups of every row of ``data``."""
        if data is self.table:
            return Rows(self, data, self.subject, self._row_groups(data, self.subject))
        subject = self.find(data, id)
        return Rows(self, data, subject, self._row_groups(data, subject))

    def find(self, data: Data, id: str | None = None) -> Codes:
        """The number of the subject of every row. -1: ``where=`` leaves it out."""
        id = id or self.id
        if id is None or self.id is None:
            raise InputError(
                "id=: name the variable with the subject. "
                "Both tables must have it, so that they fit together."
            )
        if id == self.id and id not in data.names:
            raise InputError(self._other_id(data))
        codes, values = data.codes(id, "id=")
        position = np.array([self.position.get(v, -1) for v in values] + [-1])
        subject = position[codes]
        if (codes < 0).any():
            raise InputError(
                f"id=: {id} is empty in {many(int((codes < 0).sum()), 'row')} of the "
                "data. Write whose rows they are, or leave them out."
            )
        self._check_unknown(values, position[:-1], id)
        return subject

    def _other_id(self, data: Data) -> str:
        """The records name the subject in another way: find the one with the ids."""
        known = {*self.everybody.codes(str(self.id))[1]}
        shared = {n: len(known.intersection(data.codes(n)[1])) for n in data.names}
        best = max(shared, key=lambda n: shared[n], default="...")
        new = f'{{"{best if shared.get(best) else "..."}": "{self.id}"}}'
        return (
            f"id=: the subjects are in {self.id}, and these data have no variable of "
            "this name. Give the variable with the subject the same name: "
            f"data.rename({'columns=' if data.is_pandas else ''}{new})."
        )

    def _check_unknown(self, values: list[Any], position: Any, id: str) -> None:
        lost = [v for v, p in zip(values, position, strict=True) if p < 0]
        if not lost:
            return
        known = set(self.everybody.codes(str(self.id))[1])
        strange = sorted((text_of(v) for v in lost if v not in known), key=natural)
        if not strange:
            return
        if len(strange) == len(values) and known:
            here = self.everybody.codes(str(self.id))[1][0]
            there = next(v for v in lost if v not in known)
            if isinstance(here, str) != isinstance(there, str):
                text, number = "text", "numbers"
                if isinstance(here, str):
                    text, number = number, text
                raise InputError(
                    f"id=: {id} holds {text} in the data, {there!r}, and {number} "
                    f"among the subjects, {here!r}. Write both the same way."
                )
            raise InputError(
                f"id=: no {id} of the data is among the subjects. The data have "
                f"{strange[0]!r}, the subjects {text_of(here)!r}. Are the ids written "
                "differently?"
            )
        raise InputError(
            f"id=: {many(len(strange), 'subject')} of the data "
            f"{'is' if len(strange) == 1 else 'are'} not in the table of all subjects: "
            f"{', '.join(strange[:3])}{', ...' if len(strange) > 3 else ''}. "
            "Add them there, or leave their rows out. To leave out subjects "
            "in all tables, use where= of ts.subject_data."
        )

    def _row_groups(self, data: Data, subject: Codes) -> list[Mask]:
        self._check_same_group(data, subject)
        members = [np.append(g.members, False)[subject] for g in self.groups]
        if not self.moving:
            return members
        own: dict[int, dict[str, Mask]] = {}
        for i, name in enumerate(self.by):
            if name in self.moving and name in data.names:
                spelled = {name: self._spelled_out(i)}
                own[i] = {o.label: o.mask for o in levels_of(data, name, spelled)}
        out = []
        for g, mine in zip(self.groups, members, strict=True):
            if 0 in own:
                mine = mine & np.any([own[0][part] for part in g.parts], axis=0)
            if 1 in own:
                mine = mine & own[1][g.names[1]]
            out.append(mine)
        missing = [name for name in self.moving if name not in data.names]
        single = [m for g, m in zip(self.groups, out, strict=True) if g.kind == SINGLE]
        open_ = bool(missing) and bool((np.sum(single, axis=0) > 1).any())
        if missing and not own:  # nothing says it, also not for a group left out
            levels = self.by_levels[self.by.index(missing[0])]
            two = self._in_two(unnamed(self.table, missing[0], levels), levels)
            open_ |= bool(np.append(two, False)[subject].any())
        if open_:
            name = missing[0]
            raise InputError(
                f"by=: some subjects have more than one {name}, so every row of the "
                f"data must say which one. Add the variable {name} to the data."
            )
        return out

    def _spelled_out(self, which: int) -> dict[str, list[Any]]:
        name = self.by[which]
        values = self.table.codes(name)[1]
        return {
            one.label: Found(v for v, hit in zip(values, one.hits, strict=False) if hit)
            for one in self.by_levels[which]
        }

    def _check_same_group(self, data: Data, subject: Codes) -> None:
        """Two tables with the same variable must not disagree."""
        first = np.zeros(self.count + 1, int)
        first[self.subject[::-1]] = np.arange(self.table.count)[::-1]
        for name in self.by:
            if name not in data.names:
                continue
            here, mine = data.codes(name)
            there, yours = self.table.codes(name)
            if (there != there[first[self.subject]]).any():
                continue  # a subject has two values, so there is nothing to compare
            at = {text_of(v): i for i, v in enumerate(yours)}
            there = np.array([at[text_of(v)] for v in yours] + [-1])[there]
            same = np.array([at.get(text_of(v), -2) for v in mine] + [-3])[here]
            known = (subject >= 0) & (here >= 0)
            theirs = there[first[subject]] if len(there) else np.full(len(here), -1)
            known &= theirs >= 0
            wrong = np.flatnonzero(known & (same != theirs))
            if len(wrong):
                i = int(wrong[0])
                raise InputError(
                    f"by=: the two tables disagree about {name}. Subject "
                    f"{self.table.codes(str(self.id))[1][int(subject[i])]!r} has "
                    f"{mine[here[i]]!r} in the data and "
                    f"{yours[theirs[i]]!r} among the subjects."
                )


@dataclass(frozen=True)
class Rows:
    """The rows of a table, each with its subject and its groups."""

    people: People
    data: Data
    subject: Codes
    """The number of the subject, -1 for one that is left out."""
    groups: list[Mask]

    def subjects(self, rows: Mask) -> int:
        """How many different subjects."""
        found = self.subject[rows]
        return len(np.unique(found[found >= 0]))
