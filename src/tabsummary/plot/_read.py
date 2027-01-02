"""From the user's tables to what a figure draws: subjects, their groups and values."""

from __future__ import annotations

import re
from collections.abc import Container, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .._ask import Ask, ask, one_table
from .._data import Codes, Data, Floats, is_frame, text_of
from .._errors import InputError, nearest
from .._groups import JOINED, SINGLE, TOTAL, Group, Level, levels_of, unnamed
from .._names import in_text as in_text
from .._package_words import each_row_or_id
from ..stat._input import confidence_level
from ._colors import RESPONSES

DAYS = {"days": 1.0, "weeks": 7.0, "months": 30.4375, "years": 365.25}


def no_table(name: str, data: Any) -> None:
    """Stop if the user gives a finished table. Only ``forest`` draws one."""
    if name == "forest" or not callable(getattr(data, "__tabreport__", None)):
        return
    raise InputError(
        f"{name}(): a figure needs your data, not a finished table. Write "
        f"ts.plot.{name}(data, ...) with your data frame, or study.plot.{name}(...) "
        "after study = ts.subject_data(...)."
    )


def question(
    name: str, data: Any, words: Mapping[str, Any], *parts: Any,
    events: bool = False, counts: bool = False,
) -> Ask:  # fmt: skip
    """The data, the subjects and the groups, with the words of the user.

    ``subject_data=`` can be what ``ts.subject_data`` gave. Without data, its subjects
    are the data. ``parts``: parts of the figure that can have a table of their own, as
    ``marks=`` has. ``levels=`` can name their variables too. ``events``: the figure
    counts events, so no row for any of the subjects is a result, and not a mistake.
    ``counts``: it prints a number of subjects, so the call must say who a row is.
    """
    _check_who(name, words, counts)
    asked = _with_parts(name, data, words, parts)
    people = asked.people
    for by, levels in zip(
        people.by, people.by_levels if people.by else (), strict=True
    ):
        _check_overlap(by, levels, people.table.codes(by)[1])
    if not events or asked.same_table:
        some_rows(asked, words)
    return asked


def _check_who(name: str, words: Mapping[str, Any], counts: bool) -> None:
    """Stop if nobody says who a row is, or two words do. 7 rows can be 4 subjects."""
    each = words.get("one_row_per_subject", False)
    who = each_row_or_id(words.get("id"), one_row_per_subject=each)
    if words.get("subject_data") is not None:
        if each:
            raise InputError(
                "subject_data= says already who the subjects are. Leave "
                "one_row_per_subject= out."
            )
    elif counts and who is None:
        raise InputError(
            f'{name}(): say who a row is: id="id" names the variable with the '
            "subject. If each row is one subject, write one_row_per_subject=True. If "
            "some subjects have no row, give the table of all subjects too: "
            "subject_data=."
        )


def _check_overlap(name: str, levels: Sequence[Level], values: Sequence[Any]) -> None:
    """Two groups may share values only if one contains the other."""
    for one, other in combinations(levels, 2):
        both = one.hits & other.hits
        if not both.any() or (both == one.hits).all() or (both == other.hits).all():
            continue
        shared = [text_of(v) for v, hit in zip(values, both, strict=False) if hit]
        raise InputError(
            f"levels=: {one.label!r} and {other.label!r} of {name} both hold "
            f"{', '.join(shared[:3])}, so these subjects would count twice. Change one "
            "of the two. A class may contain a whole other one."
        )


def some_rows(asked: Ask, words: Mapping[str, Any]) -> None:
    if words.get("where") and not asked.data.count:
        raise InputError(
            "where=: no rows are left. Look at the values of its variables in your "
            "data."
        )


def _with_parts(
    name: str, data: Any, words: Mapping[str, Any], parts: Sequence[Any]
) -> Ask:
    marks = words.get("marks")
    parts = (*parts, *(marks.values() if isinstance(marks, Mapping) else ()))
    tables = [
        p["data"] for p in parts if isinstance(p, Mapping) and is_frame(p.get("data"))
    ]
    levels = words.get("levels")
    if not tables or not isinstance(levels, Mapping):
        return _question(name, data, words)
    main = [
        data,
        getattr(words.get("subject_data"), "_data", words.get("subject_data")),
    ]
    known = {c for t in main if t is not None for c in _names(t)}
    other = {c for t in tables for c in _names(t)} - known
    rest = {k: v for k, v in levels.items() if k not in other}
    asked = _question(name, data, {**words, "levels": rest or None})
    more = {k: v for k, v in levels.items() if k in other}
    asked.levels = {**asked.levels, **more}
    return asked


def _names(table: Any) -> Sequence[str]:
    return table.names if isinstance(table, Data) else Data(table).names


def _question(name: str, data: Any, words: Mapping[str, Any]) -> Ask:
    from .._subject_data import SubjectData

    keys = ("id", "by", "where", "levels", "total", "labels")
    said = {k: words[k] for k in keys if words.get(k) is not None}
    subject_data = words.get("subject_data")
    if isinstance(subject_data, SubjectData):
        return subject_data._question(name, data, said)
    if data is None:
        raise InputError(f"{name}(): give your data first.")
    rest = {k: said.get(k) for k in ("id", "by", "where", "levels", "labels")}
    table, people = one_table(
        data, subject_data=subject_data, total=said.get("total", False), **rest
    )
    return ask(name, table, people, levels=said.get("levels"))


def split(asked: Ask, panels: Any) -> None:
    """``panels=``: one plot for each value of this variable."""
    if panels is None:
        return
    if not isinstance(panels, str):
        raise InputError("panels=: write one variable.")
    if panels not in asked.people.table.names:
        asked.data.need(panels, "panels=")
    asked.panels = panels


def split_first(data: Any, first: Any) -> tuple[Any, Any]:
    """``safety.plot.waterfall("PCHG")`` has no table: then the subjects are it."""
    if data is not None and not is_frame(data):
        if is_frame(first):
            raise InputError(f"Write the table first, then the variable {data!r}.")
        if first is None:
            return None, data
    return data, first


def column(asked: Ask, name: Any, word: str) -> str:
    """The variable that the figure needs, or an error that helps."""
    if name is None:
        raise InputError(f"{asked.name}(): name a variable with {word}")
    return asked.data.need(name, word.partition(",")[0].rstrip("."))


def subject_names(asked: Ask) -> list[str]:
    """The id of each subject as text, or the number of the row."""
    people = asked.people
    if people.id is None:
        return [str(i + 1) for i in range(people.count)]
    return [text_of(v) for v in people.table.codes(people.id)[1]]


def subject_text(asked: Ask, name: str, word: str) -> list[str]:
    """A variable of the subjects as text, for example ``SEX``. Empty stays empty."""
    table, subject = _table_with(asked, name, word)
    out = [""] * asked.people.count
    for i, value in zip(subject, table.values(name), strict=True):
        if i >= 0 and value is not None:
            out[int(i)] = text_of(value)
    return out


def subject_numbers(asked: Ask, name: str, word: str) -> Floats:
    """One number for each subject, ``nan`` where there is none."""
    table, subject = _table_with(asked, name, word)
    out = np.full(asked.people.count, np.nan)
    for i, value in zip(subject, table.finite(name, word), strict=True):
        if i < 0 or value != value:
            continue
        if out[i] == out[i] and out[i] != value:
            raise InputError(
                f"{word}: subject {subject_names(asked)[i]} has two values of {name}: "
                f"{out[i]:g} and {value:g}. Choose the rows with where=."
            )
        out[i] = value
    return out


def _table_with(asked: Ask, name: str, word: str) -> tuple[Data, Codes]:
    """The table that has this variable: the subjects first, then the data."""
    people = asked.people
    if name in people.table.names or name not in asked.data.names:
        people.table.need(name, word)
        return people.table, people.subject
    return asked.data, asked.rows.subject


# ---- a word for each subject: its color, its panel


@dataclass(frozen=True)
class Split:
    """A variable that puts each subject in one class, for example its best response."""

    name: str
    label: str
    levels: list[str]
    code: NDArray[np.int64]
    """For each subject, the number of its level. -1 for no value."""
    number: bool = False
    """Are the values amounts, such as doses?"""
    named: bool = False
    """Did the user write the levels, so that the legend lists all of them?"""
    places: Mapping[str, int] | None = None
    """For groups: ``People.places``."""

    def in_legend(self, seen: Container[str | None]) -> list[str]:
        """The levels that the legend lists: those in the figure.

        A level that the user wrote in ``levels=`` is listed also when nobody has it.
        """
        return [v for v in self.levels if self.named or v in seen]

    def of(self, subject: int) -> str | None:
        i = int(self.code[subject])
        return None if i < 0 else self.levels[i]

    def counts(self, shown: Any) -> list[int]:
        """How many of the subjects in ``shown`` have each level."""
        code = self.code[shown]
        return [int((code == i).sum()) for i in range(len(self.levels))]


COLOR_KEYS = ("data", "value", "where", "id")


def split_by(asked: Ask, said: Any, word: str) -> Split:
    """Read ``color="SEX"``, or ``{"data": adrs, "value": "AVALC", "where": {...}}``."""
    if isinstance(said, str):
        table, subject = _table_with(asked, said, word)
        return _split(asked, table, subject, said, word)
    if not isinstance(said, Mapping):
        raise InputError(
            f'{word}: write a variable, or {{"data": table, "value": "variable"}}, '
            f"not {said!r}."
        )
    for key in said:
        if key not in COLOR_KEYS:
            raise InputError(
                f"{word}: {key!r} is not known. "
                + nearest(key, COLOR_KEYS)
            )
    if "value" not in said:
        raise InputError(f'{word}: name the variable, "value": "...".')
    name = said["value"]
    if said.get("data") is None:
        table, subject = _table_with(asked, name, word)
        keep = table.where(said.get("where"), word)
        subject = np.where(keep, subject, -1)
    else:
        table, subject = other_table(asked, said["data"], said.get("id"), said, word)
        table.need(name, word)
    return _split(asked, table, subject, name, word)


def other_table(
    asked: Ask, native: Any, id: str | None, said: Mapping[str, Any], word: str
) -> tuple[Data, Codes]:
    """Another table of the user: only the rows of ``where``, with their subjects."""
    if asked.people.id is None:
        raise InputError(
            f"{word}: another table needs id=, the variable with the subject. "
            "Both tables must have it."
        )
    table = Data(native, None)
    # What the user wrote in labels= wins over the names inside this table.
    known = (table.labels, asked.people.table.labels, asked.data.labels)
    table.labels = {k: v for labels in known for k, v in labels.items()}
    table = table.keep(table.where(said.get("where"), word))
    return table, asked.people.rows(table, id).subject


def values_in_order(asked: Ask, table: Data, name: str) -> list[Level]:
    """The levels of a variable. Responses stand in the order CR, PR, SD, PD, NE."""
    return in_order(table, name, asked.levels)


def in_order(table: Data, name: str, levels: Mapping[str, Any]) -> list[Level]:
    if name not in levels:
        texts = {text_of(v) for v in table.codes(name)[1]}
        if texts and texts <= set(RESPONSES):
            here = [r for r in RESPONSES if r in texts]
            return levels_of(table, name, {name: here})
    return levels_of(table, name, levels)


def _split(asked: Ask, table: Data, subject: Codes, name: str, word: str) -> Split:
    kept = table if (subject >= 0).all() else table.keep(subject >= 0)
    subject = subject[subject >= 0]
    levels = values_in_order(asked, kept, name)
    code = np.full(asked.people.count, -1, np.int64)
    for i, level in enumerate(levels):
        who = np.unique(subject[level.mask])
        taken = who[code[who] >= 0]
        if len(taken):
            other = levels[int(code[taken[0]])].label
            raise InputError(
                f"{word}: subject {subject_names(asked)[int(taken[0])]} has two values "
                f"of {name}, {other!r} and {level.label!r}. Choose the rows with "
                '"where": {...}.'
            )
        code[who] = i
    if levels and (more := unnamed(kept, name, levels)).any():
        lost = [text_of(v) for v in kept.keep(more).codes(name)[1]]
        raise InputError(
            f"levels=: {name} also holds {', '.join(map(repr, lost[:5]))}. "
            "Name all values, because each subject needs a color."
        )
    known = {**kept.labels, **asked.people.table.labels, **asked.data.labels}
    label = known.get(name) or name
    names, named = [v.label for v in levels], name in asked.levels
    return Split(name, label, names, code, kept.is_number(name), named)


def group_split(asked: Ask) -> Split | None:
    """The groups of ``by=`` as a class for each subject."""
    if not asked.people.by:
        return None
    single = [g for g in asked.groups if g.kind == SINGLE]
    for g in asked.groups:
        if g.kind == JOINED and (g.members & ~_in_any(asked, single)).any():
            raise InputError(
                f"levels=: {g.names[0]!r} combines groups that are not in the figure "
                "themselves, and this figure shows each subject once. Name every group "
                "of the data."
            )
    code = np.full(asked.people.count, -1, np.int64)
    for i, g in enumerate(single):
        code[g.members] = i
    names = [", ".join(g.names) for g in single]
    known = {**asked.people.table.labels, **asked.data.labels}
    label = " and ".join(known.get(b) or b for b in asked.people.by)
    return Split("by", label, names, code, named=True, places=asked.people.places)


def not_compared(ref: Group, groups: Sequence[Group]) -> str:
    """A note on the added groups that share subjects with the reference."""
    names = [
        ", ".join(g.names)
        for g in groups
        if g.key != ref.key and (g.members & ref.members).any()
    ]
    if not names:
        return ""
    return (
        f"Not compared with {', '.join(ref.names)}, because of common subjects: "
        f"{', '.join(names)}."
    )


def in_groups(asked: Ask) -> NDArray[np.bool_]:
    """Subjects that belong to a group. All of them if there is no ``by=``."""
    if not asked.people.by:
        return np.ones(asked.people.count, bool)
    return _in_any(asked, [g for g in asked.groups if g.kind != TOTAL])


def _in_any(asked: Ask, groups: Sequence[Group]) -> NDArray[np.bool_]:
    out = np.zeros(asked.people.count, bool)
    for g in groups:
        out |= g.members
    return out


def panels_of(
    asked: Ask, name: Any, known: Sequence[Split | None] = ()
) -> tuple[list[str], Split | None]:
    """The headings of the small figures, and where each subject belongs."""
    if name is None:
        return [""], None
    if not isinstance(name, str):
        raise InputError("panels=: write one variable.")
    for one in known:
        if one is not None and one.name == name:
            return one.levels, one
    split = split_by(asked, name, "panels=")
    return split.levels, split


# ---- time


@dataclass(frozen=True)
class Time:
    """How the time of the data is shown."""

    factor: float = 1.0
    unit: str = ""
    days: bool = False
    """Are the values days of a study, where the first day is 1?"""


def unit_of(said: Any) -> Any:
    """``"Day"`` and ``"Days"`` are ``"days"``. Another word stays: ``"cycles"``."""
    text = said.strip().lower() if isinstance(said, str) else said
    return next((unit for unit in DAYS if text in (unit, unit[:-1])), said)


def time_of(time_unit: str | None, display_unit: str | None) -> Time:
    """``time_unit="days", display_unit="months"``: a month has 30.4375 days."""
    time_unit, display_unit = unit_of(time_unit), unit_of(display_unit)
    for word, unit in (("time_unit", time_unit), ("display_unit", display_unit)):
        if unit is not None and unit not in DAYS:
            raise InputError(
                f"{word}=: {unit!r} is not known. {nearest(unit, DAYS, 'Write one of')}"
            )
    if display_unit is not None and time_unit is None:
        raise InputError(
            'display_unit= needs time_unit=, the unit in your data: "days".'
        )
    if time_unit is None:
        return Time()
    show = display_unit or time_unit
    return Time(DAYS[time_unit] / DAYS[show], show, time_unit == "days")


_UNITS = re.compile(r"\b(?:minutes|hours|days|weeks|months|years)\b", re.IGNORECASE)
_UNIT = re.compile(r"\b(?:minute|hour|day|week|month|year)\b", re.IGNORECASE)


def time_label(label: str, column: str, unit: str) -> str:
    """What the axis measures and its unit: ``Overall survival (months)``.

    A variable without a label is ``Time (months)``. A unit in the label becomes the one
    that is shown.
    """
    if not unit:
        return label
    if _UNITS.search(label) and label != column:
        return _UNITS.sub(
            lambda m: unit.capitalize() if m[0][0].isupper() else unit, label
        )
    if (found := _UNIT.search(label)) and found[0].lower() == unit[:-1]:
        return label
    if found or (label == column and " " not in label):
        return f"Time ({unit})"
    return f"{label}, {unit}" if label.endswith((")", "]")) else f"{label} ({unit})"


def no_unit(time_unit: str | None, display_unit: str | None, own: str | None) -> None:
    """Dates have no unit. ``own``: the unit if the user wrote none."""
    word = "display_unit" if display_unit is not None else "time_unit"
    if display_unit is not None or time_unit != own:
        raise InputError(
            f"{word}=: the data hold dates, which have no unit. Leave it out, or "
            'calculate the days first: df["day"] = df["date"] - df["start"].'
        )


def people_text(count: int) -> str:
    return "1 subject" if count == 1 else f"{count} subjects"


def groups_text(names: Sequence[str]) -> str:
    """``"2 groups: Drug, Placebo"``."""
    if len(names) == 1:
        return "1 group"
    return f"{len(names)} groups: {', '.join(names)}"


def not_shown(total: int, reasons: Mapping[str, int]) -> str:
    """Return ``"4 of 30 subjects are not shown: 3 with no scan, 1 with ..."``."""
    gone = {k: n for k, n in reasons.items() if n}
    count = sum(gone.values())
    if not count:
        return ""
    is_are = "is" if count == 1 else "are"
    why = ", ".join(f"{n} {reason}" for reason, n in gone.items())
    return f"{count} of {people_text(total)} {is_are} not shown: {why}."


def highlighted(asked: Ask, said: Any, shown: Any) -> list[int] | None:
    """The subjects that ``highlight=`` names."""
    if said is None:
        return None
    names = subject_names(asked)
    many = said if isinstance(said, list | tuple | set) else [said]
    out = []
    for one in many:
        found = [i for i in np.flatnonzero(shown) if names[i] == text_of(one)]
        if not found:
            here = [names[i] for i in np.flatnonzero(shown)]
            raise InputError(
                f"highlight=: subject {one!r} is not in this figure. "
                + nearest(one, here, "There are")
            )
        out += [int(i) for i in found]
    return out


# ---- the level of an interval


def two_levels(where: str, one: float, other: float) -> str:
    return (
        f"{where}: {100 * one:.10g}% and {100 * other:.10g}% in one figure. Its "
        "intervals have one level. Write the same one everywhere."
    )


def level_of(
    name: str, word: str, level: float | None, confidence: float | None,
    named: bool = True,
) -> float:  # fmt: skip
    """The level of the intervals: of the word, as in the tables, or of ``confidence=``.

    ``word``: how the word is written with a level, ``stats="mean ({}% ci)"``.
    ``named``: a word names the interval that is drawn, or none is drawn.
    """
    if confidence is None:
        return 0.95 if level is None else level
    said = confidence_level(confidence)
    if level is not None and level != said:
        raise InputError(two_levels(f"{name}()", level, said))
    if named and level is None:
        raise InputError(
            f"{name}(): the level stands in the word, "
            f"{word.format(f'{100 * said:.10g}')}. Leave out confidence=."
        )
    return said
