"""Random figures: long names, many groups, odd sizes, and any methods together."""

from __future__ import annotations

import random
import warnings
from typing import Any

import numpy as np
import pandas as pd

import tabsummary as ts

WORDS = [
    "Drug", "Placebo", "Chemotherapy", "New-combination", "of", "the", "50", "mg",
    "twice", "daily", "High", "dose", "Xanomeline", "(N=20)", "Women", "Men", "65-74",
    "years", "Unresectable",
]  # fmt: skip
VISITS = ["Baseline", "End of treatment", "Follow-up visit at month 12"]
SIZES, WIDTHS = (5, 8, 12), (3.5, 4.7, 7.2)


def random_figure(seed: int) -> tuple[Any, list[str]]:
    """A figure, and the methods that made it."""
    r, g = random.Random(seed), np.random.default_rng(seed)

    def name(k: int) -> str:
        return " ".join(r.sample(WORDS, k))

    groups = [f"{name(r.choice([1, 1, 2, 4]))} {i}" for i in range(r.randint(1, 6))]
    panels = [
        f"{name(r.choice([1, 2, 6]))} {i}" for i in range(r.choice([1, 1, 1, 2, 3, 5]))
    ]
    scale = r.choice([1, 10, 30, 400, 20000])
    split = "panel" if len(panels) > 1 else None
    says: list[str] = []
    curves = r.random() < 0.65
    if curves:
        n = r.choice([20, 60, 300, 3000])
        data = pd.DataFrame(
            {
                "t": np.round(g.exponential(scale, n), 2) + 0.01,
                "event": g.integers(0, 2, n),
                "group": g.choice(groups, n),
                "panel": g.choice(panels, n),
            }
        )
        plot = ts.plot.survival(
            data, time="t", event={"event": 1}, panels=split,
            by="group" if len(groups) > 1 else None,
            labels={"t": name(r.choice([1, 3, 9]))},
        )  # fmt: skip
        if len(groups) > 1 and r.random() < 0.5:
            plot = plot.add_comparison(
                "hazard ratio (ci)", "p-value", reference=groups[0]
            )
    else:
        places = r.choice(
            [
                [*range(0, 24, 3)],
                [f"Week {w}" for w in (0, 2, 4, 8, 12, 24)],
                VISITS,
                [*pd.date_range("2024-01-01", periods=9, freq="MS")],
            ]
        )
        rows = [
            {"x": x, "group": a, "panel": b, "n": int(g.integers(0, 2000)),
             "y": (v := float(g.normal(50, 20) * scale / 10)),
             "low": v - scale, "high": v + scale}
            for a in groups for b in panels for x in places
        ]  # fmt: skip
        plot = ts.plot.Figure(
            pd.DataFrame(rows), x="x", by="group", panels=split,
            labels={"y": name(r.choice([1, 3, 12]))},
            levels={"x": places} if isinstance(places[0], str) else None,
        )  # fmt: skip
        method = r.choice(["add_line", "add_points", "add_bars"])
        ends = {"low": "low", "high": "high"} if r.random() < 0.5 else {}
        plot = getattr(plot, method)(y="y", **ends)
        says.append(method)
        if r.random() < 0.5:
            plot = plot.add_table(text="n", label="Number of subjects")
            says.append("add_table")
    place = r.choice(["top", "bottom", "left", "right", "lines", "upper right"])
    turn = r.choice([0, 30, 45, 90, -45])
    title = name(9)
    steps: dict[str, tuple[float, Any]] = {
        f"legend {place}": (0.4, lambda p: p.legend(place)),
        "legend border": (0.2, lambda p: p.legend(border=True)),
        f"rotation {turn}": (0.3, lambda p: p.x_axis(rotation=turn)),
        "border": (0.3, lambda p: p.borders().minor_grid()),
        "title": (0.3, lambda p: p.title(title).add_footnote(title * 3)),
        "refline y": (0.3, lambda p: p.add_refline(y=20, label=name(2))),
    }
    if curves:
        steps |= {
            "two reflines x": (
                0.3,
                lambda p: p.add_refline(x=scale, label=name(2)).add_refline(
                    x=scale * 1.05, label=name(3)
                ),
            ),
            "three rows": (
                0.3,
                lambda p: p.axis_table("at risk", "events", "censored"),
            ),
            "results inside": (0.2, lambda p: p.add_stats(loc="lower left")),
        }
    for word, (often, step) in steps.items():
        if r.random() < often:
            plot = step(plot)
            says.append(word)
    size, wide = r.choice(SIZES), r.choice(WIDTHS)
    high = r.choice(["auto", "auto", 3, 5, 8])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        plot = plot.font(fontsize=size).layout(width=wide, height=high)
    return plot, [*says, f"{size} pt, {wide} x {high} in"]
