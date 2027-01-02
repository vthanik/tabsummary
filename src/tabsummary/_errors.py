"""What goes wrong, said in plain words.

The look and the files of a table come from `tabreport`. So both packages have the same
two classes of errors, and one ``except ts.InputError`` is enough.
"""

from __future__ import annotations

import re
import sys
import warnings
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from difflib import get_close_matches

from tabreport._errors import InputError as InputError
from tabreport._errors import ReportError

SummaryError = ReportError


class NoStepError(InputError, AttributeError):
    """A step that does not exist. As an ``AttributeError``, ``hasattr`` works too."""


class SummaryWarning(UserWarning):
    """The result was created, but it needs your attention."""


def need_dictionary(value: object, word: str, example: str) -> None:
    """Stop at ``levels=["F", "M"]``, and show the dictionary."""
    if value is not None and not isinstance(value, Mapping):
        raise InputError(f"{word}: write a dictionary, {word}{example}, not {value!r}.")


def with_labels(
    labels: Mapping[str, str] | None,
    example: str = '{"age": "Age (years)"}',
    usual: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """``labels=`` over the ``usual`` ones of the study. Two that swap names stop."""
    need_dictionary(labels, "labels=", example)
    every = {**(usual or {}), **(labels or {})}
    texts = {str(k).strip().casefold(): (k, str(v).strip()) for k, v in every.items()}
    for name, text in every.items():
        said = str(text).strip().casefold()
        other, goes = texts.get(said, (name, ""))
        if other != name and goes.casefold() != said:
            raise InputError(
                f"labels=: {name!r} would print as {text!r}, and {text!r} is the name "
                f"of another variable, which prints as {goes!r}. Write another text."
            )
    return every


_heard: ContextVar[set[str] | None] = ContextVar("heard", default=None)


@contextmanager
def warn_once(heard: set[str]) -> Iterator[None]:
    """A table reads the data when a step is written, and again when it prints."""
    before = _heard.set(heard)
    try:
        yield
    finally:
        _heard.reset(before)


def warn(text: str) -> None:
    """Warn, and point at the line of the user, not at one of our two packages."""
    heard = _heard.get()
    said = text.removeprefix("rows=: ").removeprefix("where=: ")
    # A condition of rows= is checked in the step, and is one of where= at the print.
    if heard is not None and said in heard:
        return
    level, frame = 1, sys._getframe()
    # contextlib stands between a "with" of ours and the code after its "yield".
    ours = ("tabsummary", "tabreport", "contextlib")
    while frame.f_back and frame.f_globals["__name__"].partition(".")[0] in ours:
        level, frame = level + 1, frame.f_back
    warnings.warn(text, SummaryWarning, stacklevel=level)
    if heard is not None:
        heard.add(said)


OTHER_NAMES = {
    "average": "mean", "avg": "mean", "std": "sd", "stdev": "sd", "stddev": "sd",
    "count": "n", "pct": "percent", "total": "sum", "mann-whitney": "wilcoxon",
    "mann whitney": "wilcoxon", "mannwhitney": "wilcoxon", "rank sum": "wilcoxon",
    "cum": "cumulative n", "nmiss": "missing",
    "welch": "t test", "logrank": "log-rank", "chi2": "chi-square",
    "geomean": "geometric mean", "geo mean": "geometric mean",
    "gmean": "geometric mean", "std dev": "sd", "standard deviation": "sd",
    "stderr": "se", "std err": "se", "std error": "se", "sem": "se",
    "standard error": "se", "var": "variance", "n miss": "missing",
    "nmissing": "missing", "nobs": "n", "freq": "n", "q25": "q1", "q75": "q3",
    "lower quartile": "q1", "upper quartile": "q3", "first quartile": "q1",
    "third quartile": "q3", "q2": "median", "q50": "median", "qrange": "iqr",
    "interquartile range": "iqr", "minimum": "min", "maximum": "max",
    "clm": "mean ci", "lclm": "mean ci low", "uclm": "mean ci high",
    "skew": "skewness", "kurt": "kurtosis", "coefficient of variation": "cv",
    "bh": "fdr", "benjamini-hochberg": "fdr", "pctn": "percent", "perc": "percent",
    "percentage": "percent",
}  # fmt: skip
"""What people write who know pandas, SAS or R, and our word. Only for the errors."""


def bare(word: str) -> str:
    """``word`` without what is easily written in another way: "event free"."""
    return re.sub(r"[\s_-]", "", word).lower()


def nearest(word: object, known: Iterable[object], what: str = "Known are") -> str:
    """``Did you mean 'x'?``, or the list of what is known."""
    names = [*dict.fromkeys(str(k) for k in known)]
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
