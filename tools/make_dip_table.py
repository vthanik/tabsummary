"""Calculate the table for the p-value of ``ts.stat.dip``, and print it.

For each size, 200,000 samples from a uniform distribution. The result is always the
same. ``python tools/make_dip_table.py`` takes about a minute on ten processors.
"""

from __future__ import annotations

import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from tabsummary.stat.shape import _TAILS, dip_of

SIZES = (4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 30, 50, 100, 200, 500, 1000, 5000, 20000)
SAMPLES, PARTS = 200_000, 100


def dips(size: int, part: int) -> list[float]:
    rng = np.random.default_rng([size, part])
    once = np.ones(size, np.int64)
    return [dip_of(np.sort(rng.random(size)), once) for _ in range(SAMPLES // PARTS)]


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        for size in SIZES:
            found = [*pool.map(dips, [size] * PARTS, range(PARTS))]
            points = math.sqrt(size) * np.quantile(found, [1 - t for t in _TAILS])
            row = ", ".join(f"{p:.4f}" for p in points)
            print(f"    {size}: ({row}),", flush=True)
