"""How many decimals a number prints with: the steps ``.precision()`` of a table."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ._errors import InputError
from ._print import Places
from ._words import (
    CENTRE,
    MEASURED,
    SAME,
    SHARE,
    SPREAD,
    WHOLE,
    Slot,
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


def _without_sign(precision: str) -> str:
    """``".1%"`` and ``"xx.x%"`` without the sign."""
    if not precision.endswith("%"):
        return precision
    return precision[:-1] + "f" * precision.startswith(".")


@dataclass(frozen=True, slots=True)
class Step:
    """One ``.precision()``."""

    what: str | Mapping[str, str]
    """The format of all measured numbers, or of each statistic by its name."""
    of_rows: bool = False
    """Does it name its rows, ``.precision(rows=)``? Then it wins over the others."""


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
        if slot.precision is not None:
            return slot.precision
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
        words += [slot.base] + (["ci"] if slot.name != slot.base else [])
        out = DEFAULTS.get(kind, CENTRE)
        best = (False, 0)
        for i, step in enumerate(self.steps):
            said = []  # how exactly the step names this number, and its decimals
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
                if (step.of_rows, at) >= best:
                    best, out = (step.of_rows, at), text
        return out

    def _error(self, kind: str) -> str:
        """The precision of the standard error of a percent, or of a ratio."""
        out = ERRORS[kind]
        for i, step in enumerate(self.steps):
            if not isinstance(step.what, str) and "se" in step.what:
                self.used.add(i)
                out = step.what["se"]
        return _without_sign(out)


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
