"""Made-up patients with a tumor. No public study has all that these figures need."""

from __future__ import annotations

import numpy as np
import pandas as pd

RESPONSES = ["CR", "PR", "SD", "PD", "NE"]


def people(n: int = 30, seed: int = 4) -> pd.DataFrame:
    """One row for each subject: arm, treatment time, why it stopped, death."""
    rng = np.random.default_rng(seed)
    days = rng.integers(40, 600, n)
    why = rng.choice(["Progression", "Side effect", "Own wish", "Ongoing"], n)
    died = np.where(why == "Progression", days + rng.integers(0, 80, n), np.nan)
    return pd.DataFrame(
        {
            "id": [f"P{i + 1:02d}" for i in range(n)],
            "arm": np.where(np.arange(n) % 2, "Drug B", "Drug A"),
            "days": days, "why": why, "died": died,
            "confirmed": rng.choice(["Y", "N"], n),
        }
    )  # fmt: skip


def best(subjects: pd.DataFrame, seed: int = 5) -> pd.DataFrame:
    """The best change. The last three have no row, the one before has no value."""
    rng = np.random.default_rng(seed)
    ids = list(subjects["id"])[:-3]
    change = np.round(rng.normal(-25, 40, len(ids)).clip(-100, None), 1)
    change[0], change[-1] = 138.4, np.nan
    return pd.DataFrame({"id": ids, "change": change})


def response(changes: pd.DataFrame, seed: int = 6) -> pd.DataFrame:
    """The recorded response. It does not always follow from the change."""
    rng = np.random.default_rng(seed)
    kind = np.select(
        [changes["change"] <= -100, changes["change"] <= -30, changes["change"] < 20],
        ["CR", "PR", "SD"], "PD",
    ).astype(object)  # fmt: skip
    kind[rng.integers(0, len(kind), 4)] = "PD"
    return pd.DataFrame({"id": changes["id"], "param": "BOR", "resp": kind})


def scans(changes: pd.DataFrame, seed: int = 7) -> pd.DataFrame:
    """Several scans for each subject."""
    rng = np.random.default_rng(seed)
    rows = []
    for one, change in changes.dropna().itertuples(index=False):
        for k, day in enumerate(np.cumsum(rng.integers(38, 62, rng.integers(1, 8)))):
            value = change * (1 - np.exp(-(k + 1) / 1.3)) + rng.normal(0, 5)
            rows.append((one, int(day), round(max(value, -100.0), 1)))
    return pd.DataFrame(rows, columns=["id", "day", "change"])


def doses(subjects: pd.DataFrame, seed: int = 8) -> pd.DataFrame:
    """Periods with a dose, one after the other."""
    rng = np.random.default_rng(seed)
    rows = []
    for one, end in zip(subjects["id"], subjects["days"], strict=True):
        cut = int(rng.integers(10, end - 5))
        rows += [(one, 1, cut, 81), (one, cut + 1, int(end), 54)]
    return pd.DataFrame(rows, columns=["id", "start", "end", "dose"])
