"""Small steps that the calculations in sas/, r/ and pilot/ share."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd


def limits(answer: Any, name: str = "", tail: str = "") -> dict[str, float]:
    """The two ends of an interval, as "<name> low<tail>" and "<name> high<tail>"."""
    if isinstance(answer, tuple):
        low, high = answer[:2]
    else:
        low, high = answer.conf_low, answer.conf_high
    start = f"{name} " if name else ""
    return {f"{start}low{tail}": low, f"{start}high{tail}": high}


def p(answer: Any, name: str) -> dict[str, float]:
    """A test: "<name>" and "<name> p"."""
    return {name: answer.statistic, f"{name} p": answer.p_value}


def one_by_one(d: pd.DataFrame, count: str = "count") -> pd.DataFrame:
    """One row for each subject, where the data have one row for many."""
    return d.loc[d.index.repeat(d[count])].drop(columns=count).reset_index(drop=True)


def crossed(
    d: pd.DataFrame, row: str, column: str, count: str, rows: Iterable[Any],
    columns: Iterable[Any],
) -> np.ndarray:  # fmt: skip
    """A table of counts, with the rows and columns in the order that you name."""
    t = d.pivot_table(index=row, columns=column, values=count, aggfunc="sum")
    return t.reindex(index=list(rows), columns=list(columns)).fillna(0).to_numpy(float)
