"""``.add_comparison()``: how much the groups of a figure differ, and by which test."""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations
from typing import TYPE_CHECKING, Any

from .._errors import InputError, nearest, one_of
from .._groups import SINGLE, Group
from .._words import ci
from ..stat._input import confidence_level
from ._decimals import formats, of_theme
from ._read import two_levels
from ._visits import group_name

if TYPE_CHECKING:
    from .figure import Figure

WHERE = "add_comparison()"
P = "p-value"
PAIRS = "all pairs"
AT_ONCE = ""
"""Instead of a reference: one test of all groups."""
NEEDS_COMPARISON = (
    'needs a comparison. Write .add_comparison("p-value", reference="Placebo") before.'
)
NO_ROWS = (
    'has one row for each group, and "all pairs" gives several p-values for a group. '
    "Write one group in reference=, or print one pair with .add_bracket()."
)
NOT_BESIDE = (
    "panels= puts each group into a panel of its own, so nothing stands side by side. "
    "Leave out panels=."
)
NOT_ESTIMABLE: Mapping[str, Any] = {
    "statistic": P, "value": float("nan"), "text": "NE", "method": "not estimable",
}  # fmt: skip
"""The p-value where there is nobody to compare with, or where all values are equal."""
_WORD = re.compile(
    r"(.+?)(?: \((?:(\d+(?:\.\d+)?) ?% ?)?(?:([a-z].*?) )?ci\))?", re.IGNORECASE
)
"""``"p-value"``, ``"difference (ci)"``, ``"difference (90% newcombe ci)"``."""


@dataclass(frozen=True)
class Comparison:
    """What the user asked for."""

    statistics: tuple[str, ...]
    """Without their intervals: ``"difference"``."""
    to: str
    groups: tuple[str, ...]
    """Those that take part in a test. Groups that share subjects do not."""
    test: str = ""
    level: float | None = None
    method: str | None = None
    favors: tuple[str, str] | None = None
    strata: tuple[str, ...] = ()
    """Variables. The groups are compared inside each of their values."""

    @property
    def pairs(self) -> list[tuple[str, str]]:
        """Which groups are compared, the reference first."""
        if self.to == PAIRS:
            return [*combinations(self.groups, 2)]
        return [(self.to, one) for one in self.groups if one != self.to]


@dataclass(frozen=True)
class Comparable:
    """What a figure can compare, and how it is drawn with it."""

    draw: Callable[[Comparison | None], Figure]
    statistics: tuple[str, ...]
    """All that it can compare: ``"difference (ci)"``."""
    groups: tuple[str, ...]
    joined: tuple[str, ...] = ()
    """All subjects together, and groups that combine others."""
    tests: tuple[str, ...] = ()
    """The first one is used if nothing is said."""
    sides: bool = False
    """Is there an axis with a side that favors a group?"""
    strata: bool = False
    """Can it compare inside strata?"""
    at_once: bool = False
    """Can it test all groups at once, without a reference?"""
    pairs: bool = False
    """Can it compare every group with every other?"""
    no: str = ""
    """Why nothing can be compared, although other figures of this kind can."""
    level: float | None = None
    """Of the intervals, if the user wrote one."""
    at_level: Callable[[float], Figure] | None = None
    """The figure with another level, if one level holds for all of its intervals."""


def comparable(
    draw: Callable[[Comparison | None], Figure], groups: Sequence[Group], **more: Any
) -> Figure:
    """The figure as it is without a comparison, and what one needs."""
    single = tuple(group_name(g) for g in groups if g.kind == SINGLE)
    joined = tuple(group_name(g) for g in groups if g.kind != SINGLE)
    how = Comparable(draw, **{"groups": single, "joined": joined, **more})
    if not how.no and len(how.groups) + len(how.joined) < 2:
        how = replace(how, no="this figure has one group. Name the variable with the "
                              "groups, by=.")  # fmt: skip
    return draw(None)._with(_comparable=how)


def compared(
    plot: Figure, said: Sequence[Any], to: Any, tests: Any, favors: Any,
    strata: Any = None,
) -> Figure:  # fmt: skip
    """The same figure with one more comparison, and all its other steps again."""
    can = plot._comparable
    if can is None:
        raise InputError(f"{WHERE}: a {plot._spec.name} plot compares no groups.")
    if can.no:
        raise InputError(f"{WHERE}: {can.no}")
    how = _read(can, said, to, tests, favors, plot._compared)
    if strata is not None:
        how = replace(how, strata=_strata(can, strata))
    if can.at_level and how.method:
        raise InputError(_one_method(WHERE, how.statistics[0], how.level))
    return again(plot, with_level(can, how.level, WHERE), how)


def _one_method(where: str, name: str, level: float | None) -> str:
    said = f"{100 * level:.10g}% " if level else ""
    return (
        f"{where}: the interval of the {name} has one method here. Write "
        f'"{name} ({said}ci)".'
    )


def with_level(can: Comparable, level: float | None, where: str) -> Comparable:
    """The same with the level of a word, ``"hazard ratio (90% ci)"``."""
    if level is None or can.at_level is None or level == can.level:
        return can
    if can.level is not None:
        raise InputError(two_levels(where, level, can.level))
    made = can.at_level(level)._comparable
    assert made is not None
    return made


def word_level(
    where: str, word: str, known: Mapping[str, str], can: Comparable | None
) -> tuple[str, float | None]:
    """``"median (90% ci)"``: the statistic of the legend, and 0.9.

    ``known``: by statistic its heading.
    """
    found = _WORD.fullmatch(word)
    if word in known or not found or found[0] == found[1]:
        return word, None
    name = found[1]
    level = confidence_level(float(found[2]) / 100) if found[2] else None
    if name not in known:
        return (name, level) if can_add(can, name).endswith("ci)") else (word, None)
    if "CI)" not in known[name]:
        raise InputError(f'{where}: {name!r} has no interval. Write "{name}".')
    if found[3]:
        raise InputError(_one_method(where, name, level))
    if level and not (can and can.at_level) and f"{ci(level)})" not in known[name]:
        raise InputError(
            f"{where}: the level of this interval stands in the call. Write "
            f"confidence={level:.10g} where the figure is made."
        )
    return name, level


def again(plot: Figure, can: Comparable, how: Comparison | None) -> Figure:
    """The figure drawn anew, with all its steps."""
    return _anew(plot, lambda: can.draw(how)._with(_comparable=can, _compared=how))


def with_formats(plot: Figure, said: Mapping[str, str]) -> Figure:
    """The figure drawn anew, with these formats of its numbers."""
    plot = plot._with(_formats={**(plot._formats or {}), **said})
    can, make = plot._comparable, plot._make
    with warnings.catch_warnings():  # the figure has given its warnings before
        warnings.simplefilter("ignore")
        if can:
            return again(plot, can, plot._compared)
        assert make is not None
        return _anew(plot, make)


def _anew(plot: Figure, draw: Callable[[], Figure]) -> Figure:
    with formats({**of_theme(plot._study_theme), **(plot._formats or {})}):
        new = draw()._with(
            _theme=plot._theme, _study=plot._study, _size=plot._size,
            _across=plot._across, _change=plot._change, _formats=plot._formats,
            _make=plot._make, _own=plot._own, _themed=plot._themed,
            _study_look=plot._study_look, _study_theme=plot._study_theme,
        )  # fmt: skip
        with warnings.catch_warnings():  # each step has given its warning before
            warnings.simplefilter("ignore")
            for name, args, words in plot._steps:
                new = getattr(new, name)(*args, **words)
    return new


def _read(
    can: Comparable, said: Sequence[Any], to: Any, tests: Any, favors: Any,
    old: Comparison | None,
) -> Comparison:  # fmt: skip
    if not said:
        raise InputError(
            f"{WHERE}: say what is compared, for example "
            f'add_comparison({_all(can)}, reference="{can.groups[0]}").'
        )
    names: list[str] = []
    level, method = (old.level, old.method) if old else (None, None)
    for word in said:
        name, own_level, own_method = _word(can, word)
        names.append(name)
        level, method = own_level or level, own_method or method
    if old:
        names = [n for n in can.statistics if _bare(n) in {*names, *old.statistics}]
        names = [_bare(n) for n in names]
        if old.to == AT_ONCE and (to is not None or names != [P]):
            raise InputError(
                f"{WHERE}: this figure has one p-value of all groups already. Write "
                f"all in one call, {WHERE[:-1]}{_all(can)}, "
                f'reference="{can.groups[0]}").'
            )
        if to is not None and to != old.to:
            raise InputError(
                f"{WHERE}: the groups are compared with {old.to!r} already, and a "
                f"figure has one reference. Leave out reference={to!r}."
            )
        to = old.to
    if len([n for n in names if n != P]) > 1:
        both = " and ".join(repr(n) for n in names if n != P)
        raise InputError(f"{WHERE}: a figure has room for one of {both}.")
    to = _reference(can, names, to)
    if tests is not None:
        if P not in names:
            raise InputError(f'{WHERE}: tests= is the test of the "{P}". Add it.')
        one_of(tests, can.tests, f"{WHERE}: tests")
    test = tests or (old.test if old else "") or next(iter(can.tests), "")
    sides = _sides(can, favors) or (old.favors if old else None)
    strata = old.strata if old else ()
    return Comparison(tuple(names), to, can.groups, test, level, method, sides, strata)


def _strata(can: Comparable, said: Any) -> tuple[str, ...]:
    if not can.strata:
        raise InputError(
            f"{WHERE}: strata= is for survival(). Other figures compare all subjects "
            "together."
        )
    names = [said] if isinstance(said, str) else said
    good = isinstance(names, list | tuple) and names
    if not good or not all(isinstance(one, str) for one in names):
        raise InputError(
            f'{WHERE}: strata= is a variable or a list of them, strata=["sex"], not '
            f"{said!r}."
        )
    return tuple(dict.fromkeys(names))


def can_add(can: Comparable | None, word: str) -> str:
    """The word of ``.add_comparison()`` that gives this statistic, or nothing."""
    if can is None or can.no:
        return ""
    return next((one for one in can.statistics if _bare(one) == word), "")


def _all(can: Comparable) -> str:
    return ", ".join(f'"{one}"' for one in can.statistics)


def _bare(word: str) -> str:
    return word.removesuffix(" (ci)")


def _word(can: Comparable, word: Any) -> tuple[str, float | None, str | None]:
    """``"difference (90% newcombe ci)"``: the statistic, 0.9, the method."""
    found = _WORD.fullmatch(word.strip()) if isinstance(word, str) else None
    name = found[1].lower() if found else ""
    known = {_bare(one): one for one in can.statistics}
    if found is None or name not in known:
        raise InputError(
            f"{WHERE}: {word!r} is no comparison that this figure can draw. "
            + nearest(name or word, can.statistics, "Write")
        )
    interval = bool(re.search(r"\bci\)$", word.strip(), re.IGNORECASE))
    if interval != known[name].endswith("ci)"):
        raise InputError(f'{WHERE}: write "{known[name]}", not {word!r}.')
    level = confidence_level(float(found[2]) / 100) if found[2] else None
    return name, level, found[3].lower() if found[3] else None


def _reference(can: Comparable, names: Sequence[str], to: Any) -> str:
    """The group of ``reference=``. A p-value of two groups needs none."""
    tested = P in names
    if to is None:
        if tested and len(names) == 1 and len(can.groups) == 2:
            return can.groups[0]
        if can.at_once and names == [P]:
            return AT_ONCE
        raise InputError(
            f"{WHERE}: write reference=, the group that the others are compared with, "
            f"for example reference={can.groups[0]!r}."
        )
    if to == PAIRS and can.pairs:  # one pair is an ordinary comparison
        return PAIRS if len(can.groups) != 2 else can.groups[0]
    if to in can.joined and tested:
        raise InputError(
            f"{WHERE}: {to!r} combines other groups, so it takes no part in a test. "
            + _known(can)
        )
    if to not in (*can.groups, *can.joined):
        groups = (*can.groups, *([PAIRS] if can.pairs else []))
        raise InputError(
            f"{WHERE}: reference=: there is no group {to!r}. "
            + nearest(to, groups, "The groups are")
        )
    return str(to)


def _known(can: Comparable) -> str:
    return f"The groups are: {', '.join(map(repr, can.groups))}."


def _sides(can: Comparable, favors: Any) -> tuple[str, str] | None:
    if favors is None:
        return None
    if not can.sides:
        raise InputError(
            f"{WHERE}: favors= is for the figure dots(), which draws the comparison on "
            "an axis."
        )
    if isinstance(favors, str) or len(favors) != 2:
        raise InputError(
            f'{WHERE}: favors= is two texts, ("More with placebo", "More with the '
            'drug").'
        )
    return str(favors[0]), str(favors[1])


def not_tested(groups: Sequence[Group]) -> str:
    """The note on groups without a p-value."""
    names = [group_name(g) for g in groups if g.kind != SINGLE]
    if not names:
        return ""
    what = "it combines" if len(names) == 1 else "they combine"
    return f"No {P} for {' and '.join(names)}: {what} other groups."


def p_notes(tests: Sequence[Mapping[str, Any]], more: str = "") -> list[str]:
    """How the p-values were calculated, written while they are shown."""
    tests = [r for r in tests if r["value"] == r["value"]]
    out = [f"{P}: {m}." for m in dict.fromkeys(r["method"] for r in tests)]
    out += [n for n in dict.fromkeys(r.get("note") for r in tests) if n]
    if len(tests) > 1:
        out.append("The p-values are not adjusted for multiple comparisons.")
    return [*out, more] if more else out
