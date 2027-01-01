"""The time of a rate: its unit, and where it ends."""

from __future__ import annotations

from typing import Any

import numpy as np

from ._data import Codes, Floats

YEARS = {
    "hours": 365.25 * 24, "days": 365.25, "weeks": 365.25 / 7, "months": 12.0,
    "years": 1.0,
}  # fmt: skip
"""How many of them are a year."""


def unit_of(said: Any) -> Any:
    """``"days"``, also for ``"Day"``. Anything else comes back as it is."""
    text = said.strip().lower() if isinstance(said, str) else said
    return next((unit for unit in YEARS if text in (unit, unit[:-1])), said)


def until_first(time: Floats, subject: Codes, day: Floats) -> Floats:
    """The time of each subject, which ends at the first of these days.

    ``subject`` and ``day`` belong to the events. A day after the end changes nothing.
    """
    out = time.copy()
    np.minimum.at(out, subject, day)
    return out
