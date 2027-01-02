"""How many decimals a number prints with: the steps ``.precision()`` of a table."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from ._errors import InputError
from ._print import Places, is_precision
from ._words import (
    CENTRE,
    MEASURED,
    SAME,
    SHARE,
    SPREAD,
    WHOLE,
    Slot,
    by_keyword,
    is_statistic,
    kind_of,
)

PERCENT = ".1f"
"""A percent, if nobody says otherwise. Then 100 has no decimals: "86 (100)"."""

DEFAULTS = {
    "share": SHARE,
    "cv": ".1f",
    "ratio": ".2f",
    "p": ".3f",
    "time": ".1f",
    CENTRE: CENTRE,
    SPREAD: SPREAD,
    SAME: SAME,
}


ERRORS = {SHARE: ".2f", "ratio": ".3f"}
"""A standard error on the scale of a percent, or of a number without a unit: one
decimal more than the estimate has."""


def _without_sign(precision: Any) -> Any:
    """``".1%"`` and ``"xx.x%"`` without the sign."""
    if precision is None or not precision.endswith("%"):
        return precision
    return precision[:-1] + "f" * precision.startswith(".")


@dataclass(frozen=True, slots=True)
class Step:
    """One ``.precision()``."""

    what: str | Mapping[str, str | None]
    """The format of all measured numbers, or of each statistic by its name. A name
    with None: a function of the theme, which `tabreport` prints."""
    of_rows: bool = False
    """Does it name its rows, ``.precision(rows=)``? Then it wins over the others."""
    of_theme: bool = False
    """Is it of a theme? Then every step of the table wins over it."""


@dataclass(frozen=True, slots=True)
class Look:
    """What all steps together say."""

    steps: tuple[Step, ...] = ()
    used: set[int] = field(default_factory=set, compare=False)
    """Which steps made a cell. The rest did nothing."""

    def precision(
        self, slot: Slot, kind: str | None = None, measure: str | None = None
    ) -> str:
        """``".1f"`` or one of the words of `DEFAULTS`.

        ``kind``: what an effect is like, because a difference of percents prints as
        a percent, and a difference of means as a mean. ``measure``: its name,
        ``"risk ratio"``.
        """
        return self.chosen(slot, kind, measure)[0]

    def chosen(
        self, slot: Slot, kind: str | None = None, measure: str | None = None
    ) -> tuple[str, bool]:
        """The same, and whether the table says it, so that a theme leaves it."""
        if slot.precision is not None:
            return slot.precision, True
        effect = kind_of(slot.name) == "effect"
        if slot.name == "se" and kind in ERRORS:
            return self._error(kind)
        kind = kind if effect and kind else kind_of(slot.name)
        name = measure if effect and measure else slot.base
        words = [name]  # from the general word to the special one
        beside = None  # what stands in the columns that are compared
        if name.endswith("ratio"):
            words = ["ratio", name]
        elif effect:
            beside = {SHARE: "percent", CENTRE: "mean"}.get(kind)
            if name in ("median difference", "q1 difference", "q3 difference"):
                beside = name.split()[0]
            words = ["difference", name]
        elif kind == SHARE:
            words = ["percent", name]
        words += [slot.base]
        if slot.name != slot.base:  # a theme can name "mean ci" alone
            words += ["ci", f"{slot.base} ci", slot.name]
        out = DEFAULTS.get(kind, CENTRE)
        best, own = (False, False, 0), False
        for i, step in enumerate(self.steps):
            # How exactly the step names this number, and its decimals.
            said: list[tuple[int, str | None]] = []
            if isinstance(step.what, str):
                said = [(0, step.what)] if kind in MEASURED else []
            else:
                if beside and beside in step.what:
                    # A difference of percents is in points, so without the sign.
                    said = [(1, _without_sign(step.what[beside]))]
                said += [
                    (at, step.what[word])
                    for at, word in enumerate(words, 2) if word in step.what
                ]  # fmt: skip
            self.used.update([i] if said else [])
            for at, text in said:
                if (key := (not step.of_theme, step.of_rows, at)) >= best:
                    best, own = key, text is not None
                    out = DEFAULTS.get(kind, CENTRE) if text is None else text
        return out, own

    def _error(self, kind: str) -> tuple[str, bool]:
        """The precision of the standard error of a percent, or of a ratio."""
        out, own = ERRORS[kind], False
        for i, step in enumerate(self.steps):
            if not isinstance(step.what, str) and step.what.get("se"):
                self.used.add(i)
                out, own = str(step.what["se"]), True
        return _without_sign(out), own


def of_theme(said: Iterable[Mapping[str, Any]]) -> list[Step]:
    """The steps ``.precision()`` of a theme, which serves many tables.

    What only `tabreport` can print, such as a function, is left to it.
    """
    out = []
    for words in said:
        every = words.get("format")
        if isinstance(every, str) and is_precision(every):
            out.append(Step(every, of_theme=True))
        named = {by_keyword(k): v for k, v in words.items() if k != "format"}
        known = {k: v if _fits(k, v) else None for k, v in named.items()
                 if is_statistic(Slot(k).base)}  # fmt: skip
        out += [Step(known, of_theme=True)] if known else []
    return out


def _fits(name: str, text: Any) -> bool:
    try:
        check_fits(Slot(name).base, text if is_precision(text) else "")
    except InputError:
        return False
    return is_precision(text)


def check_fits(name: str, text: str) -> None:
    """Precisions that would do nothing, or nothing that makes sense."""
    kind = CENTRE if name == "ci" else kind_of(name)
    if kind == WHOLE:
        raise InputError(f".precision(): {name} is a whole number and has no decimals.")
    if text.startswith("data") and kind not in (CENTRE, SPREAD, SAME, "effect"):
        raise InputError(
            f".precision(): {name} does not come from the decimals of your data. "
            "Write for example '.1f'."
        )
    if kind == "p" and text.startswith(".0"):
        raise InputError(
            f".precision(): a p-value needs decimals, and {text!r} has none: 0.04 and "
            "0.9 would both be <1. Write '.3f'."
        )
    if kind not in (SHARE, "cv", "effect") and name != "ci":
        check_percent(name, text)


def check_percent(name: str, text: str) -> None:
    """The sign is for percents. A mean of 75.2% would be wrong."""
    if text.endswith("%"):
        raise InputError(
            f".precision(): {name} is no percent, so {text!r} does not fit. "
            f"Write {_without_sign(text)!r}."
        )


def default_places(precision: str, own: Places) -> int | None:
    """Decimals of the three default words, ``None`` for a written precision."""
    return {CENTRE: own.centre, SPREAD: own.spread, SAME: own.same}.get(precision)
