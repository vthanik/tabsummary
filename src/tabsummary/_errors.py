"""What goes wrong, said in plain words."""

from __future__ import annotations

import re
import sys
import warnings
from collections.abc import Iterable
from difflib import get_close_matches


class SummaryError(Exception):
    """Base class of all errors of this package."""


class InputError(SummaryError, ValueError):
    """An argument is not valid. The message says what to write instead."""


class SummaryWarning(UserWarning):
    """The result was created, but it needs your attention."""


def warn(text: str) -> None:
    """Warn, and point at the line of the user, not at one of this package."""
    level, frame = 1, sys._getframe()
    package = __name__.partition(".")[0]
    while frame.f_back and frame.f_globals.get("__name__", "").startswith(package):
        level, frame = level + 1, frame.f_back
    warnings.warn(text, SummaryWarning, stacklevel=level)


OTHER_NAMES = {
    "average": "mean", "avg": "mean", "std": "sd", "stdev": "sd", "stddev": "sd",
    "count": "n", "pct": "percent", "total": "sum", "mann-whitney": "wilcoxon",
    "mann whitney": "wilcoxon", "mannwhitney": "wilcoxon", "rank sum": "wilcoxon",
    "cum": "cumulative n", "nmiss": "missing", "pctsum": "percent of sum",
    "welch": "t test", "logrank": "log-rank", "chi2": "chi-square",
    "geomean": "geometric mean", "geo mean": "geometric mean",
}  # fmt: skip
"""What people write who know another program."""


def bare(word: str) -> str:
    """``word`` without what is easily written in another way: "event free"."""
    return re.sub(r"[\s_-]", "", word).lower()


def nearest(word: object, known: Iterable[object], what: str = "Known are") -> str:
    """``Did you mean 'x'?``, or the list of what is known."""
    names = [str(k) for k in known]
    text = str(word).lower()
    near = [n for n in names if bare(n) == bare(text)]
    near += [n for n in names if n == OTHER_NAMES.get(text)]
    near += [n for n in names if len(text) > 3 and n.lower().startswith(f"{text} ")]
    near = near or get_close_matches(str(word), names, 1, 0.5)
    if not near:
        low = {n.lower(): n for n in names}
        near = [low[m] for m in get_close_matches(str(word).lower(), low, 1, 0.5)]
    if near:
        return f"Did you mean {near[0]!r}?"
    if not names:
        return ""
    more = ", ..." if len(names) > 12 else ""
    return f"{what}: {', '.join(map(repr, names[:12]))}{more}."


def one_of(value: object, known: Iterable[str], name: str) -> str:
    """``value`` if it is known, else an error that helps."""
    names = list(known)
    if isinstance(value, str) and value in names:
        return value
    listed = ", ".join(map(repr, names))
    raise InputError(f"{name}= must be one of {listed}, not {value!r}.")
