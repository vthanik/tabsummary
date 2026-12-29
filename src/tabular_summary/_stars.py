"""Stars for small p-values."""

from __future__ import annotations

from collections.abc import Sequence

LIMITS = (0.05, 0.01, 0.001)
"""One star for each limit that a p-value stays below."""


def stars(p: float, limits: Sequence[float] = LIMITS) -> str:
    """``"**"`` for 0.004. Nothing for a p-value that is not known."""
    return "*" * sum(p < limit for limit in limits)


def note(limits: Sequence[float] = LIMITS) -> str:
    """What the stars mean: ``"* p < 0.05, ** p < 0.01, *** p < 0.001."``."""
    said = (f"{'*' * i} p < {limit:g}" for i, limit in enumerate(limits, 1))
    return ", ".join(said) + "."
