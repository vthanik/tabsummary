"""``count_stats=`` and ``summary_stats=``: the statistics of all steps, said once.

They stand in ``table()`` or in ``ts.subject_data()``. ``stats=`` of a step replaces
them. ``n`` means subjects in a count and values in a summary, so there are two words.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import _add_rate
from ._errors import InputError
from ._patterns import names_variables, spread
from ._words import CUMULATIVE, PERCENTILE, Pattern, read_cells

COUNTS = "n (%)"
COUNTED = {"n", "N", "percent", "events"}
"""What a count can show."""
SUMMARY = ("n", "mean (sd)", "median", "min, max")
WORDS = ("count_stats", "summary_stats")


@dataclass(frozen=True, eq=False)
class Common:
    """The statistics of a step without ``stats=``."""

    count_stats: Any = COUNTS
    summary_stats: Any = SUMMARY
    said: tuple[str, ...] = ()
    """The words of ``table()``. A step must use them."""

    def of(self, word: str, variable: Any, names: Sequence[str]) -> Any:
        """``{"LB*": "median"}`` as in ``stats=`` of a step. The others have the usual.

        ``names``: all variables of the data.
        """
        stats = getattr(self, word)
        if not for_variables(stats, names):
            return stats
        return spread(stats, names, f"{word}=").get(variable, getattr(Common, word))


def for_variables(stats: Any, names: Sequence[str]) -> bool:
    """Is each key a variable? In a step without a star the keys are texts of rows."""
    own = isinstance(stats, Mapping) and bool(stats) and {*stats} <= {*names}
    return own or names_variables(stats, names)


def read_common(words: Mapping[str, Any], study: Mapping[str, Any]) -> Common:
    """``words``: those of ``table()``, which win. ``study``: of the subject data."""
    check_common(words)
    usual = {name: study.get(name) for name in WORDS if study.get(name) is not None}
    own = {name: words[name] for name in WORDS if words.get(name) is not None}
    return Common(**{**usual, **own}, said=tuple(own))


def check_common(words: Mapping[str, Any]) -> None:
    """A mean in ``count_stats=`` stops before any step."""
    for name in WORDS:
        stats = words.get(name)
        if stats is None:
            continue
        before = "percent" if name == "count_stats" else "mean"
        for p in _cells(stats, f"{name}=", before):
            if name == "count_stats":
                check_counted(p, "count_stats=")
            else:
                check_summarized(p, "summary_stats=", None)


def stats_of(words: Mapping[str, Any]) -> list[Pattern]:
    """All cells of both words."""
    said = [(words.get(name), name) for name in WORDS]
    return [p for stats, name in said if stats is not None
            for p in _cells(stats, f"{name}=")]  # fmt: skip


def _cells(stats: Any, word: str, before: str = "mean") -> list[Pattern]:
    """The cells of all variables, if the keys of a dictionary are patterns."""
    by_name = isinstance(stats, Mapping) and any("*" in str(key) for key in stats)
    return [p for one in (stats.values() if by_name else [stats])
            for p in read_cells(one, word, before)]  # fmt: skip


def check_counted(p: Pattern, word: str) -> None:
    """``word``: where the statistic stands, ``add_count()`` or ``count_stats=``."""
    common = word == "count_stats="
    if p.call is not None:
        there = "summary_stats=" if common else ".add_summary()"
        raise InputError(
            f"{word}: a function calculates with numbers, so it belongs to {there}."
        )
    _add_rate.not_here(p, word)
    names = {s.base for s in p.slots}
    if CUMULATIVE[0] in names and "percent" in names and "n" not in names:
        raise InputError(
            f"{word}: {p.text!r} puts a cumulative count beside the percentage of one "
            'row. Write "cumulative n (cumulative %)".'
        )
    right = f"summary_stats={p.text!r}" if common else (
        f".add_summary(..., stats={p.text!r})"
    )  # fmt: skip
    if names & {"missing", "missing percent"}:
        raise InputError(
            f'{word}: the row "Missing" comes by itself if the variable has empty '
            f"values. For a numeric variable write {right}."
        )
    if other := sorted(names - {*COUNTED, *CUMULATIVE}):
        from .stat import numbers  # loads scipy, and only an error needs it

        said = f"{other[0]!r} in {p.text!r} is not a count."
        if all(x in numbers.WORDS or PERCENTILE.fullmatch(x) for x in other):
            said = f"{other[0]!r} is a statistic of numbers. Write {right}."
        raise InputError(
            f'{word}: {said} Here you can write "n (%)", "n", "%", "events" or '
            '"% (ci)".'
        )


def check_summarized(p: Pattern, word: str, column: str | None) -> None:
    """``column``: the first one of the step, or None for ``summary_stats=``."""
    _add_rate.not_here(p, word)
    if shares := {s.base for s in p.slots} & {"percent", "events"}:
        name = "%" if "percent" in shares else "events"
        right = f"count_stats={p.text!r}"
        if column is not None:
            right = f".add_count({column!r}, stats={p.text!r})"
        raise InputError(
            f"{word}: {name!r} in {p.text!r} counts subjects. Write {right}."
        )
