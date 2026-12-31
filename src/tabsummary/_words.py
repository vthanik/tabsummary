"""Read what stands in a cell: ``"mean (sd)"``, ``"Average: {mean:.1f}"``."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from ._errors import OTHER_NAMES, InputError, bare, nearest
from ._print import is_precision

WHOLE, SHARE, CENTRE, SPREAD, SAME = "whole", "share", "centre", "spread", "same"
"""What a number is like. It decides how many decimals it gets."""

NAMES: dict[str, tuple[str, str]] = {
    # the word: (how it prints as a name, what kind of number it is)
    "n": ("n", WHOLE),
    "N": ("N", WHOLE),
    "percent": ("%", SHARE),
    "cumulative n": ("cumulative n", WHOLE),
    "cumulative percent": ("cumulative %", SHARE),
    "row percent": ("row %", SHARE),
    "column percent": ("column %", SHARE),
    "missing": ("missing", WHOLE),
    "missing percent": ("missing %", SHARE),
    "distinct": ("distinct", WHOLE),
    "events": ("events", WHOLE),
    "n unweighted": ("unweighted n", WHOLE),
    "N unweighted": ("unweighted N", WHOLE),
    "mean": ("mean", CENTRE),
    "sd": ("SD", SPREAD),
    "se": ("SE", SPREAD),
    "variance": ("variance", SPREAD),
    "median": ("median", CENTRE),
    "q1": ("Q1", CENTRE),
    "q3": ("Q3", CENTRE),
    "iqr": ("IQR", CENTRE),
    "min": ("Min", SAME),
    "max": ("Max", SAME),
    "range": ("range", SAME),
    "sum": ("sum", SAME),
    "percent of sum": ("% of sum", SHARE),
    "mode": ("mode", SAME),
    "mad": ("MAD", SPREAD),
    "cv": ("CV %", "cv"),
    "trimmed mean": ("trimmed mean", CENTRE),
    "geometric mean": ("geometric mean", CENTRE),
    "geometric sd": ("geometric SD", SPREAD),
    "geometric se": ("geometric SE", SPREAD),
    "geometric cv": ("geometric CV %", "cv"),
    "skewness": ("skewness", "ratio"),
    "kurtosis": ("kurtosis", "ratio"),
    "estimate": ("estimate", "effect"),
    "difference": ("difference", "effect"),
    "ratio": ("ratio", "ratio"),
    "risk ratio": ("risk ratio", "ratio"),
    "odds ratio": ("odds ratio", "ratio"),
    "hazard ratio": ("hazard ratio", "ratio"),
    "rate ratio": ("rate ratio", "ratio"),
    "mean ratio": ("mean ratio", "ratio"),
    "rate": ("rate", "ratio"),
    "event rate": ("event rate", "ratio"),
    "at risk": ("at risk", WHOLE),
    "cumulative events": ("cumulative events", WHOLE),
    "years": ("years", "time"),
    "censored": ("censored", WHOLE),
    "event-free": ("event-free %", SHARE),
    "mean time": ("mean time", CENTRE),
    "follow-up": ("median follow-up", CENTRE),
    "statistic": ("statistic", "ratio"),
    "p": ("p", "p"),
    "r": ("r", "ratio"),
    "stars": ("", "stars"),
}
MEASURED = (CENTRE, SPREAD, SAME, "cv")
"""Kinds of numbers that come from a column of numbers."""
COUNTED = (
    "n", "N", "percent", "events", "rate", "event rate", "at risk", "years",
    "n unweighted", "N unweighted", "cumulative n", "cumulative percent",
    "percent of sum", "row percent", "column percent",
)  # fmt: skip
"""What a cell of categories can hold, each also with its interval."""
CUMULATIVE = ("cumulative n", "cumulative percent")
"""This line and all lines above it, together."""
SUMS = ("sum", "percent of sum")
"""What a cell of categories can hold with ``sum_of=``."""
BOTH_WAYS = ("row percent", "column percent")
"""What only ``ts.crosstab`` knows: 100% is the line, or the column."""
OF_PAIRS = ("r",)
"""What only ``ts.correlations`` knows."""
OTHER = {
    "%": "percent",
    "cumulative %": "cumulative percent",
    "row %": "row percent",
    "column %": "column percent",
    "missing %": "missing percent",
    "% of sum": "percent of sum",
    "median follow-up": "follow-up",
    "low": "low",
    "high": "high",
    "ci": "ci",
}
STARS = "{stars}"
"""Needs its braces, because it stands directly behind a number."""
JOIN = {"to", "of", "and", "or", "per"}
PERCENTILE = re.compile(r"p(\d{1,2}(?:\.\d+)?)")

_INTERVALS = {
    "mean", "median", "q1", "q3", "geometric mean", "percent", "sd", "estimate",
    "difference",
    "ratio", "risk ratio", "odds ratio", "hazard ratio", "rate ratio", "mean ratio",
    "rate", "event rate", "event-free", "mean time", "follow-up", "r",
}  # fmt: skip
_ENDS = (" ci", " ci low", " ci high")

_KNOWN = sorted(
    [*NAMES, *OTHER, *(n + end for n in _INTERVALS for end in _ENDS)],
    key=len, reverse=True,
)  # fmt: skip
_PLAIN = re.compile(
    r"\{stars\}|(?<![\w-])(?:"
    + "|".join(re.escape(k).replace(r"\ ", r"[ _]") for k in _KNOWN if k != "%")
    + r")(?![\w-])|p\d{1,2}(?:\.\d+)?(?!\w)"
    r"|%(?:[ _]ci(?:[ _](?:low|high))?(?![\w-]))?|[A-Za-z][\w-]*",
    re.IGNORECASE,
)
_LEVEL = re.compile(r"\d\s*%\s*ci\b", re.IGNORECASE)
_BRACE = re.compile(r"\{([^{}]*)\}")


@dataclass(frozen=True, slots=True)
class Slot:
    """One number in a cell."""

    name: str
    """``"mean"``, or ``"mean ci"`` for both limits, ``"mean ci low"`` for one."""
    precision: str | None = None
    """Digits that were written in braces."""

    @property
    def base(self) -> str:
        """The statistic it belongs to: ``"mean"`` for ``"mean ci"``."""
        return re.sub(r" ci( low| high)?$", "", self.name)


@dataclass(frozen=True)
class Pattern:
    """One cell, ready to be filled."""

    text: str
    parts: tuple[str | Slot, ...]
    own_label: str | None = None
    call: Callable[..., Any] | None = None
    """A function of the user."""
    below: bool = False
    """An interval right after its own statistic. It stands one step further in."""
    listed: bool = False
    """The only cell of a list: ``["mean (sd)"]`` has a row below the name, and the
    text ``"mean (sd)"`` stands beside it."""

    @property
    def slots(self) -> tuple[Slot, ...]:
        return tuple(p for p in self.parts if isinstance(p, Slot))

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(s.name for s in self.slots))

    def has(self, names: Iterable[str]) -> bool:
        """Does the cell hold one of these statistics?"""
        return any(slot.base in names for slot in self.slots)

    @property
    def only_p(self) -> bool:
        """A p-value, with or without its stars, and nothing else."""
        return {*self.names} - {"stars"} == {"p"}

    def with_stars(self) -> Pattern:
        """The same cell with stars behind each p-value."""
        if "stars" in self.names:
            return self
        both = [(p, Slot("stars")) if p == Slot("p") else (p,) for p in self.parts]
        return replace(self, parts=tuple(p for pair in both for p in pair))

    @property
    def lone_interval(self) -> bool:
        return len(self.slots) == 1 and self.slots[0].name.endswith(" ci")

    @property
    def only_interval(self) -> bool:
        """An interval, or one of its limits, and nothing else."""
        return len(self.slots) == 1 and self.slots[0].name != self.slots[0].base

    def label(self, confidence: float = 0.95) -> str:
        """The name of the row: ``"Mean (SD)"``."""
        if self.own_label is not None:
            return self.own_label
        alone = len(self.slots) > 1 and "percent" not in self.names
        text = "".join(
            p
            if isinstance(p, str)
            else shown(p.name, confidence, of=alone and p.base == "percent")
            for p in self.parts
        ).strip()
        # "{geometric cv}%" and "({percent of sum}%)" name the sign twice
        text = re.sub(r"%( of \w+)?%", r"%\1", text)
        text = re.sub(r"\b([A-Za-z]+) \1\b", r"\1", text)  # "{years} years"
        if self.only_interval and not self.below:
            owner = self.slots[0].base
            text = text if owner == "percent" else f"{NAMES[owner][0]} {text}"
        return text if re.match(r"[nNr]\b", text) else text[:1].upper() + text[1:]


def ci(confidence: float) -> str:
    """``"95% CI"``."""
    return f"{confidence * 100:.10g}% CI"


def interval(method: str) -> str:
    """How a note calls an interval: ``"t interval, equal variances"``."""
    head, comma, rest = method.partition(",")
    logs = head == "t on the log scale"
    head = "t interval on the log scale" if logs else f"{head} interval"
    return head + comma + rest


def shown(name: str, confidence: float = 0.95, of: bool = False) -> str:
    """How a statistic is called. ``of``: say that the interval is of a percent."""
    if name.endswith((" ci", " ci low", " ci high")):
        return (
            ci(confidence)
            + " of %" * of
            + {"w": " low", "h": " high"}.get(name[-1], "")
        )
    if PERCENTILE.fullmatch(name):
        return f"P{name[1:]}"
    return NAMES[name][0]


def kind_of(name: str) -> str:
    """What kind of number a statistic is."""
    name = Slot(name).base
    return CENTRE if PERCENTILE.fullmatch(name) else NAMES[name][1]


def is_statistic(name: str) -> bool:
    return name in NAMES or name == "ci" or bool(PERCENTILE.fullmatch(name))


def read(pattern: Any, before: str = "mean", word: str = ".stats()") -> Pattern:
    """Read one cell. ``before``: what a ``ci`` that stands alone belongs to."""
    if callable(pattern):
        name = getattr(pattern, "__name__", "own").replace("_", " ").strip()
        label = "Own" if name == "<lambda>" else name[:1].upper() + name[1:]
        return Pattern(name, (), label, pattern)
    if not isinstance(pattern, str) or not pattern.strip():
        raise InputError(
            f"{word}: write a cell as text, for example 'mean (sd)', not {pattern!r}."
        )
    label, text = _split_label(pattern)
    if _LEVEL.search(text):
        raise InputError(
            f"{word}: write 'ci' without a number in {pattern!r}. "
            "The table prints the level. Another one: confidence=0.90."
        )
    parts = (
        _braces(text, before, word)
        if re.search("[{}]", text.replace(STARS, ""))
        else _words(text, before, word)
    )
    if not any(isinstance(p, Slot) for p in parts):
        raise InputError(f"{word}: {pattern!r} names no statistic.")
    if all(p.name == "stars" for p in parts if isinstance(p, Slot)):
        raise InputError(f"{word}: {STARS} stands behind a number, as in 'p{STARS}'.")
    return Pattern(pattern, tuple(parts), label)


def read_all(patterns: Any, before: str = "mean", word: str = ".stats()") -> Any:
    """One cell or a list of them. ``None`` stays: a heading without numbers."""
    if patterns is None:
        return None
    many = patterns if isinstance(patterns, list | tuple) else [patterns]
    out: list[Pattern] = []
    for one in many:
        owners = (_owner(p.parts, "") for p in reversed(out))
        cell = read(one, next(filter(None, owners), before), word)
        if out and cell.only_interval:
            slot, last = cell.slots[0], out[-1]
            under = slot.base in last.names
            under |= last.below and last.slots[0].base == slot.base
            cell = replace(cell, below=under and slot.name not in last.names)
        out.append(cell)
    if not out:
        raise InputError(f"{word}: the list is empty.")
    if len(out) == 1 and many is patterns:
        out[0] = replace(out[0], listed=True)
    return tuple(out)


def beside_name(cells: Sequence[Pattern]) -> bool:
    """Does one cell stand beside the name, with no row of its own?"""
    return len(cells) == 1 and not cells[0].listed


def _split_label(pattern: str) -> tuple[str | None, str]:
    """``"Average (SD): mean (sd)"`` has an own name for the row."""
    depth, ends = 0, []
    for i, sign in enumerate(pattern):
        depth += (sign == "{") - (sign == "}")
        if sign == ":" and depth == 0 and pattern[i + 1 :].strip():
            ends.append(i)
    if not ends:
        return None, pattern.strip()
    # In "Ratio 1:2: median" the name ends at the colon with a space behind it.
    end = next((i for i in ends if pattern[i + 1].isspace()), ends[0])
    return pattern[:end].strip(), pattern[end + 1 :].strip()


def _owner(parts: Iterable[str | Slot], before: str) -> str:
    """What a ``ci`` after these parts belongs to. In "mean (sd)" that is the mean."""
    own = [p.base for p in parts if isinstance(p, Slot) and p.base in _INTERVALS]
    return next((n for n in reversed(own) if n != "sd"), own[-1] if own else before)


def _words(text: str, before: str, word: str) -> list[str | Slot]:
    parts: list[str | Slot] = []
    at = 0
    for found in _PLAIN.finditer(text):
        raw = found[0]
        if raw.lower() in JOIN:
            continue
        name = _name(raw, text, word)
        if name == "cv" and Slot("geometric mean") in parts:
            name = "geometric cv"
        parts.append(text[at : found.start()])
        at = found.end()
        parts.append(_slot(name, _owner(parts, before)))
        _check_owner(parts, text, word)
        _check_centre(parts, before, text, word)
    parts.append(text[at:])
    return [p for p in parts if p != ""]


def _name(raw: str, text: str, word: str) -> str:
    if raw in ("n", "N"):
        return raw
    if raw == STARS:
        return "stars"
    low = raw.lower().replace("_", " ")
    if low == "n unweighted":
        return raw[0] + low[1:]
    if low in OTHER:
        return OTHER[low]
    if low.startswith("% ci"):
        return "percent" + low[1:]
    if low.endswith(_ENDS) and Slot(low).base in _INTERVALS:
        return low
    if low in NAMES or PERCENTILE.fullmatch(low):
        return low
    if found := _RUNNING.search(text):
        near = "cumulative %" if found[1] else "cumulative n"
        hint = f"Did you mean {near!r}?"
    else:
        known = [*NAMES, *OTHER]
        whole = _IN_BRACKETS.sub("", text)
        if any(bare(whole) == bare(n) for n in known) or whole.lower() in OTHER_NAMES:
            low = whole  # "event free" is read as "event".
        hint = nearest(low, known, "Some that exist")
    raise InputError(f"{word}: {raw!r} in {text!r} is not a statistic. {hint}")


_IN_BRACKETS = re.compile(r"[(\[]([a-zA-Z0-9 ,;-]+)[)\]]")
_RUNNING = re.compile(r"\b(?:cum|running)(?:[a-z _.-]*?(%|pct|perc))?", re.IGNORECASE)
"""How other programs call it: ``cum_freq``, ``cum. %``, ``running total``."""


def _check_owner(parts: list[str | Slot], text: str, word: str) -> None:
    """An interval right behind a cumulative number would be that of the line."""
    slots = [p for p in parts if isinstance(p, Slot)]
    if len(slots) > 1 and slots[-1].name != slots[-1].base:
        if slots[-2].name in (
            *CUMULATIVE, *BOTH_WAYS, "percent of sum", "missing percent",
        ):  # fmt: skip
            raise InputError(
                f"{word}: {slots[-2].name!r} in {text!r} has no interval. Leave 'ci' "
                "out behind it."
            )


_CENTRES = ("mean", "median", "geometric mean", "sd", "q1", "q3")


def _check_centre(
    parts: list[str | Slot], before: str, text: str, word: str
) -> None:
    """The interval of the mean must not stand behind another statistic."""
    slots = [p for p in parts if isinstance(p, Slot)]
    if len(slots) < 2 or slots[-1].name == slots[-1].base or before not in _CENTRES:
        return
    shown = {p.base for p in slots if p.name == p.base}
    if not shown & {*_INTERVALS} and not shown <= {*COUNTED}:
        raise InputError(
            f"{word}: {slots[-2].name!r} in {text!r} has no confidence interval. "
            "Leave 'ci' out, or write it behind a mean, a median or an sd."
        )


def _slot(name: str, owner: str, precision: str | None = None) -> Slot:
    if name == "ci":
        return Slot(f"{owner} ci", precision)
    if name in ("low", "high"):
        return Slot(f"{owner} ci {name}", precision)
    return Slot(name, precision)


def _braces(text: str, before: str, word: str) -> list[str | Slot]:
    parts: list[str | Slot] = []
    at = 0
    for found in _BRACE.finditer(text):
        name, _, digits = found[1].partition(":")
        if not re.fullmatch(r"[\w% .-]+", name):
            raise InputError(
                f"{word}: {{{found[1]}}} is not allowed. Between braces stands the "
                "name of a statistic, and its digits if you like: {mean:.1f}."
            )
        name = _name(name.strip(), text, word)
        if digits and not is_precision(digits):
            raise InputError(
                f"{word}: {digits!r} in {text!r} is not a precision. "
                "Write for example '.1f', '.0%' or '.3g'."
            )
        if digits and name in NAMES and NAMES[name][1] == WHOLE:
            raise InputError(
                f"{word}: {name} is a whole number and has no digits. Write "
                f"{{{name}}}, or {{percent:.0%}} for the percentage."
            )
        if digits and name == "stars":
            raise InputError(f"{word}: stars have no digits. Write {STARS}.")
        slot = _slot(name, _owner(parts, before), digits or None)
        parts += [text[at : found.start()], slot]
        _check_owner(parts, text, word)
        _check_centre(parts, before, text, word)
        at = found.end()
    rest = text[at:]
    written = " ".join(p for p in [*parts, rest] if isinstance(p, str))
    if letters := re.search(r"\w+ ?\(%\)", written):
        raise InputError(
            f"{word}: in a text with braces, {letters[0]!r} is printed as it stands. "
            "Write every number in braces: {n} ({percent:.1f})."
        )
    inside = {p.base for p in parts if isinstance(p, Slot)}
    for found in _IN_BRACKETS.finditer(written):
        names = [x.strip().lower() for x in re.split(r",|-|;", found[1])]
        lost = [x for x in names if x in NAMES or x == "ci"]
        if len(lost) == len(names) and not inside & {*lost}:
            raise InputError(
                f"{word}: in a text with braces, {found[0]!r} is printed as it stands. "
                f"Write every number in braces: {{{lost[0]}}}."
            )
    if re.search(r"[{}]", "".join(p for p in [*parts, rest] if isinstance(p, str))):
        raise InputError(f"{word}: a brace is open or closed too often in {text!r}.")
    return [p for p in [*parts, rest] if p != ""]


# ---- times and axis marks

_NUMBER = r"([-+]?\d+(?:\.\d+)?)"
_EVERY = re.compile(rf"\s*every\s+{_NUMBER}\s*", re.IGNORECASE)
_STEPS = re.compile(
    rf"\s*{_NUMBER}\s+to\s+{_NUMBER}\s+by\s+{_NUMBER}\s*", re.IGNORECASE
)


def read_times(at: Any, last: float, word: str = "at=") -> tuple[float, ...]:
    """``"every 3"``, ``"0 to 24 by 3"``, a number, or a list of numbers.

    The end is included, as in SAS. ``last``: where ``"every 3"`` ends.
    """
    if isinstance(at, str):
        if found := _EVERY.fullmatch(at):
            start = step = Decimal(found[1])
            end = Decimal(str(last))
            if step > 0 and end < start:
                return ()
        elif found := _STEPS.fullmatch(at):
            start, end, step = (Decimal(found[i]) for i in (1, 2, 3))
            step = -abs(step) if end < start else step
        else:
            raise InputError(
                f"{word} {at!r} is not clear. Write 'every 3', '0 to 24 by 3', or a "
                "list, [3, 6, 9]."
            )
        if not step or ((step < 0) != (end < start) and end != start):
            raise InputError(f"{word} {at!r}: the step does not lead to the end.")
        count = int((end - start) / step) + 1
        if count > 10_000:
            raise InputError(f"{word} {at!r} gives {count} steps. Use a larger step.")
        return tuple(float(start + i * step) for i in range(max(count, 0)))
    many = at if isinstance(at, Iterable) else [at]
    try:
        out = tuple(math.nan if isinstance(v, bool) else float(v) for v in many)
        if not all(map(math.isfinite, out)):
            raise ValueError
    except (TypeError, ValueError):
        raise InputError(
            f"{word} {at!r} must be numbers. Write 'every 3', '0 to 24 by 3', or a "
            "list, [3, 6, 9]."
        ) from None
    if not out:
        raise InputError(f"{word} is empty. Write for example [3, 6, 9].")
    return out
