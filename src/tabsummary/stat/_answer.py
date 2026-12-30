"""What every test and every estimate gives back."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, replace
from typing import Any

from ._show import Shown

AS_NUMBER = "is used as a number."
"""In a hint for the person who writes the model. It is shorter below a table."""


@dataclass(frozen=True, slots=True, repr=False)
class Answer(Shown):
    """One estimate, one test, or both.

    What does not apply is ``None``. What cannot be estimated is ``nan``.
    """

    measure: str
    """What was estimated or tested: ``"risk difference"``, ``"mean difference"``."""
    estimate: float | None = None
    std_error: float | None = None
    """On the scale of the estimate. ``None`` where only the log scale has one."""
    conf_low: float | None = None
    conf_high: float | None = None
    confidence: float | None = None
    conf_method: str | None = None
    """How the interval was made: ``"Newcombe"``."""
    statistic: float | None = None
    df: float | None = None
    df2: float | None = None
    """The second one, for an F test."""
    p_value: float | None = None
    method: str | None = None
    """Name of the test, as it can stand in a note: ``"Welch t test"``."""
    n: int | None = None
    """How many values were used."""
    note: str | None = None
    """What the reader should know, in one sentence."""
    more: dict[str, Any] = field(default_factory=dict, repr=False)
    """Other numbers of this method, by name."""

    def with_(self, **changes: Any) -> Answer:
        return replace(self, **changes)

    def as_dict(self) -> dict[str, Any]:
        """Every field but ``more``, for a table."""
        return {f.name: getattr(self, f.name) for f in fields(self) if f.name != "more"}
