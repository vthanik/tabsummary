"""Random forest plots and box plots, with any methods together."""

from __future__ import annotations

import random
import re
import warnings
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
from looking import faults
from random_figures import SIZES, WIDTHS, WORDS

import tabsummary as ts
from tabsummary import InputError

ASKED = re.compile(r"(width|height)=([\d.]+)")


def _finished(r: random.Random, plot: Any, steps: dict[str, Any]) -> tuple[Any, Any]:
    says = [word for word in steps if r.random() < 0.35]
    for word in says:
        plot = steps[word](plot)
    size, wide = r.choice(SIZES), r.choice(WIDTHS)
    high = r.choice(["auto", "auto", 4, 7])
    plot = plot.font(fontsize=size).layout(width=wide, height=high)
    return plot, [*says, f"{size} pt, {wide} x {high} in"]


def random_forest(seed: int) -> tuple[Any, Any]:
    r, g = random.Random(seed), np.random.default_rng(seed)

    def name(k: int) -> str:
        return " ".join(r.sample(WORDS, k))

    ratio, spread = r.random() < 0.7, r.choice([0.1, 0.5, 2, 5])
    scale = 1.0 if ratio else r.choice([0.01, 1, 300])
    panels = [name(r.choice([1, 4])) + f" {i}" for i in range(r.choice([1, 1, 2, 3]))]
    heads = r.random() < 0.7
    names = [(h, name(r.choice([1, 2, 6])) + f" {i}{'' if heads else h}")
             for h in [f"{name(2)} {k}" for k in range(r.randint(1, 4))]
             for i in range(r.randint(1, 5))]  # fmt: skip
    rows = []
    for panel in panels:
        for head, label in names:
            y, w = g.normal(0, spread), abs(g.normal(0.5, 0.5)) * spread
            a, b, c = (v if not ratio else float(np.exp(v)) for v in (y - w, y, y + w))
            if g.random() < 0.1:
                a = b = c = np.nan
            rows.append(
                {"panel": panel, "head": head, "label": label, "y": b * scale,
                 "a": a * scale, "b": c * scale, "n": int(g.integers(3, 90000)),
                 "p": g.random() ** 3, "text": name(1)}
            )  # fmt: skip
    plot = ts.plot.forest(
        pd.DataFrame(rows), label="label", estimate="y", conf_low="a", conf_high="b",
        row_groups="head" if heads else None,
        panels="panel" if len(panels) > 1 else None,
        columns=r.choice([None, "n", ["n", "text"]]), p_value=r.choice([None, "p"]),
        weight=r.choice([None, "n"]),
        measure="Hazard ratio" if ratio else "Mean difference",
        favors=r.choice([None, (name(1), name(1)), (name(3), name(4))]),
        labels={"n": "Number of patients"},
    )  # fmt: skip
    ends = (0.5, 2) if ratio else (-0.3 * scale, 0.3 * scale)
    return _finished(r, plot, {
        "limits": lambda p: p.x_axis(limits=ends),
        "right": lambda p: p.text_columns("estimate", loc="left"),
        "renamed": lambda p: p.text_columns({"estimate": name(3)}),
        "comma": lambda p: p.formats(decimal_mark=","),
        "title": lambda p: p.title(name(8)).add_footnote(name(12)),
        "line": lambda p: p.add_refline(x=ends[1] * 0.8, label=name(2)),
        "border": lambda p: p.borders(),
        "no names": lambda p: p.text_columns(visible=False),
    })  # fmt: skip


def random_boxes(seed: int, horizontal: bool = False) -> tuple[Any, Any]:
    r, g = random.Random(seed), np.random.default_rng(seed)

    def name(k: int) -> str:
        return " ".join(r.sample(WORDS, k))

    groups = [f"{name(r.choice([1, 1, 3]))} {i}" for i in range(r.randint(1, 5))]
    panels = [f"{name(r.choice([1, 5]))} {i}" for i in range(r.choice([1, 1, 2, 4]))]
    kind = r.choice(["none", "names", "numbers", "dates"])
    places: list[Any] = {
        "none": [0], "names": [f"{name(1)} {i}" for i in range(r.randint(1, 8))],
        "numbers": r.choice([[0, 2, 4, 8, 12], [1, 2, 50], [0.5, 1.5]]),
        "dates": [*pd.date_range("2024-01-01", periods=5, freq="MS")],
    }[kind]  # fmt: skip
    scale = r.choice([0.01, 1, 5000])
    rows = [
        {"x": x, "group": a, "panel": b, "y": float(v)}
        for a in groups for b in panels for x in places if g.random() < 0.93
        for v in g.gamma(2, 1, r.choice([2, 7, 40])) * scale
    ]  # fmt: skip
    if not rows:  # all left out by chance
        return random_boxes(seed + 1, horizontal)
    data = pd.DataFrame(rows)
    groups = [*dict.fromkeys(data["group"])]
    places = [*data["x"].unique()]
    several = len(groups) > 1
    plot = ts.plot.boxplot(
        data, "y", x=None if kind == "none" else "x", by="group" if several else None,
        panels="panel" if len(panels) > 1 else None,
        notches=r.random() < 0.3,
        whiskers=r.choice(["1.5 iqr", "min, max", "p5, p95"]),
        labels={"y": name(r.choice([1, 9]))}, horizontal=horizontal,
    )  # fmt: skip
    if several:
        plot = plot.add_comparison("p-value", reference="all pairs")
    values, at = ("x", "y") if horizontal else ("y", "x")
    steps: dict[str, Callable[[Any], Any]] = {
        "points": lambda p: p.points(), "means": lambda p: p.means(),
        "limits": lambda p: getattr(p, f"{values}_axis")(limits=(0, 3 * scale)),
        "rows": lambda p: p.axis_table("n", "median (q1, q3)"),
        "legend": lambda p: p.legend("right") if several and kind != "none" else p,
        "title": lambda p: p.title(name(8)).add_footnote(name(12)),
        "line": lambda p: p.add_refline(**{values: 2 * scale}, label=name(2)),
        "comma": lambda p: p.formats(decimal_mark=","),
    }  # fmt: skip
    if several:
        for k in range(2):
            pair = r.sample(groups, 2)
            text = r.choice(["p = {p-value}", name(3)])
            place = None if kind == "none" else r.choice(places)

            def step(p: Any, pair: Any = pair, text: str = text, x: Any = place) -> Any:
                try:
                    return p.add_bracket(*pair, text=text, **{at: x})
                except InputError as error:
                    known = "were not compared|not estimable|have a bracket"
                    if not re.search(known, str(error)):
                        raise
                    return p

            steps[f"bracket {k}"] = step
    return _finished(r, plot, steps)


def faults_of(make: Any, seed: int) -> tuple[bool, list[str]]:
    """Did it draw at the size it was given, and what is wrong with it?"""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        plot, says = make(seed)
        try:
            page, whole = plot._layout_of(), True
        except InputError as error:
            size = {k: float(v) for k, v in ASKED.findall(str(error))}
            assert size or "Write smaller letters" in str(error), f"{seed}: {error}"
            plot = (
                plot.layout(**size) if size else plot.font(fontsize=4).layout(width=40)
            )
            page, whole = plot._layout_of(), False
    return whole, [f"{seed} {says}: {f}" for f in faults(page)]


def random_bars(seed: int) -> tuple[Any, Any]:
    r, g = random.Random(seed), np.random.default_rng(seed)

    def name(k: int) -> str:
        return " ".join(r.sample(WORDS, k))

    many, long = r.choice([1, 2, 5, 12]), r.choice([1, 1, 3, 8])
    kinds = [name(long) + f" {i}" for i in range(many)]
    groups = [name(r.choice([1, 3])) + f" {i}" for i in range(r.choice([1, 2, 3, 7]))]
    panels = [name(r.choice([1, 4])) + f" {i}" for i in range(r.choice([1, 1, 2, 4]))]
    people = r.choice([3, 30, 400])
    data = pd.DataFrame(
        {
            "kind": g.choice(kinds, people), "group": g.choice(groups, people),
            "panel": g.choice(panels, people),
            "grade": g.choice(["Mild", "Moderate", "Severe"], people),
        }
    )  # fmt: skip
    several = data["group"].nunique() > 1
    split = data["panel"].nunique() > 1
    stack = r.choice([False, False, True, "grade"])
    upright = r.choice([None, None, True, False])
    plot = ts.plot.bars(
        data, "kind", one_row_per_subject=True, by="group" if several else None,
        stack=stack,
        panels="panel" if split else None, horizontal=upright,
        stats=r.choice(["percent", "percent", "n"]), labels={"kind": name(3)},
    )  # fmt: skip
    if several and stack is not True:
        plot = plot.add_comparison("p-value", reference="all pairs")
    parts = plot._spec.parts
    steps: dict[str, Callable[[Any], Any]] = {
        "title": lambda p: p.title(name(8)).add_footnote(name(12)),
        "comma": lambda p: p.formats(decimal_mark=","),
        "no numbers": lambda p: p.data_labels(visible=False),
        "legend": lambda p: p.legend("right"),
        "hatch": lambda p: p.bars(hatch="//"),
        "border": lambda p: p.borders(),
    }
    if "error_bars" in parts:
        steps["error_bars"] = lambda p: p.error_bars()
    if "axis_table" in parts:
        steps["rows"] = lambda p: p.axis_table("n")
        if plot._spec.beside:
            pair = r.sample(groups, 2)

            def step(p: Any) -> Any:
                try:
                    return p.add_bracket(*pair)
                except InputError as error:
                    known = "not compared|there is no|not estimable"
                    if not re.search(known, str(error)):
                        raise
                    return p

            steps["bracket"] = step
    return _finished(r, plot, steps)
