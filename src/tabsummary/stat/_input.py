"""Read what the user gives to a statistic."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .._errors import InputError

Floats = NDArray[np.float64]


def numbers(values: Any, name: str = "x", keep_missing: bool = False) -> Floats:
    """A float array without missing values (or with them as ``nan``)."""
    if hasattr(values, "to_numpy") or hasattr(values, "to_list"):
        values = values.to_list() if hasattr(values, "to_list") else values.to_numpy()
    if isinstance(values, str) or not isinstance(values, Iterable):
        raise InputError(f"{name} needs several numbers, not {values!r}.")
    if not isinstance(values, np.ndarray) or values.dtype == object:
        values = [np.nan if _missing(v) else v for v in values]
        texts = any(isinstance(v, str | bytes | np.datetime64) for v in values)
    else:
        texts = values.dtype.kind not in "biuf"
    if texts:
        raise InputError(f"{name} holds something that is not a number.")
    try:
        out = np.ma.filled(np.ma.asarray(values, dtype=np.float64), np.nan)
    except (TypeError, ValueError):
        raise InputError(f"{name} holds something that is not a number.") from None
    if out.ndim != 1:
        raise InputError(f"{name} must be one column of numbers.")
    # pandas reads the zero of a SAS transport file as 5.4e-79.
    out = np.where(np.abs(out) < 1e-70, 0.0, out)
    return out if keep_missing else out[~np.isnan(out)]


def _missing(value: Any) -> bool:
    return value is None or type(value).__name__ in ("NAType", "NaTType")


def confidence_level(value: Any) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not 0 < value < 1
    ):
        raise InputError(f"confidence= is a proportion such as 0.95, not {value!r}.")
    return float(value)


def counts(events: Any, out_of: Any, name: str = "events") -> tuple[Floats, Floats]:
    """Numbers of events and of subjects, checked: ``[28, 12], [75, 75]``."""
    x = numbers([events] if np.isscalar(events) else events, name)
    n = numbers([out_of] if np.isscalar(out_of) else out_of, "out_of")
    if len(x) != len(n):
        raise InputError(f"{name} has {len(x)} numbers and out_of= has {len(n)}.")
    if (x < 0).any() or (x > n).any() or (x % 1 != 0).any() or (n % 1 != 0).any():
        raise InputError(
            f"{name} must be whole numbers from 0 to out_of=. "
            f"Got {x.tolist()} out of {n.tolist()}."
        )
    return x, n
