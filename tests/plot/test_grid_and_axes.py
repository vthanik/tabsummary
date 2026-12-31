"""Grid, minor ticks, the frame, and a second axis at the top or at the right."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from odd import read

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(5)
N = 60
DATA = pd.DataFrame(
    {
        "id": range(N),
        "x": RNG.uniform(0, 20, N),
        "y": np.exp(RNG.normal(3, 1.2, N)),
        "sex": ["F", "M"] * (N // 2),
        "day": pd.Timestamp("2024-01-10")
        + pd.to_timedelta(RNG.integers(0, 600, N), "D"),
        "months": RNG.exponential(14, N).clip(0.5, 30),
        "dead": RNG.integers(0, 2, N),
    }
)


def lines(ax, which: str, kind: str = "major") -> int:
    """How many lines of the grid are drawn."""
    axis = getattr(ax, f"{which}axis")
    ticks = axis.get_major_ticks() if kind == "major" else axis.get_minor_ticks()
    return sum(t.gridline.get_visible() for t in ticks)


def second(ax, which: str):
    """The axis at the top or at the right: its places, texts and label."""
    (one,) = (a for a in ax.child_axes if a._orientation == which)
    ax.figure.draw_without_rendering()
    axis = getattr(one, f"{which}axis")
    texts = [t.get_text() for t in axis.get_majorticklabels() if t.get_visible()]
    return [*axis.get_majorticklocs()], texts, axis.get_label().get_text()


# ---- the grid


def test_the_grid_of_each_axis_goes_on_and_off() -> None:
    ax = ts.plot.bland_altman(DATA, "x", "months", id="id").axes
    assert lines(ax, "x") and lines(ax, "y")
    off = {"x_axis": {"grid": False}}
    ax = ts.plot.bland_altman(DATA, "x", "months", id="id", **off).axes
    assert not lines(ax, "x") and lines(ax, "y")


# ---- minor ticks


# ---- the frame


# ---- the second axis


# ---- errors


def test_an_axis_of_names_has_no_second_axis() -> None:
    with pytest.raises(InputError, match=r"x2_axis=.*shows names, not numbers"):
        ts.plot.waterfall(DATA, "x", id="id", x2_axis=True)
    with pytest.raises(InputError, match="has no meaning in this figure"):
        ts.plot.venn(DATA.assign(a=1, b=0), ["a", "b"], y2_axis=True)
    with pytest.raises(InputError, match="has no meaning in this figure"):
        ts.plot.venn(DATA.assign(a=1, b=0), ["a", "b"], border=True)


def test_visits_at_equal_distances_have_no_other_unit() -> None:
    visits = read("plot_labs").query("test.str.startswith('Alanine')")
    ask = {"time": "week", "id": "id", "scale": "linear"}
    ask["x_axis"] = {"scale": "steps"}
    plot = ts.plot.concentration(visits, "value", **ask, x2_axis=True)
    assert second(plot.axes, "x")[1]
    with pytest.raises(InputError, match='"steps"'):
        ts.plot.concentration(
            visits, "value", **ask, x2_axis={"multiply": 7, "label": "Day"}
        )
    ask["x_axis"]["minor_ticks"] = True
    with pytest.raises(InputError, match='"steps"'):
        ts.plot.concentration(visits, "value", **ask)
