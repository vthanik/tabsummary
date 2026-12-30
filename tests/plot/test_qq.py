"""QQ plot: places, line and limits as in R."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from odd import LONG, expected, made, points, read
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)
R = expected("plot_points")
THREE = [0, 19, -1]


def want(name: str, what: str) -> list[float]:
    return [R[f"qq {name}", f"{what}{i}"] for i in (1, 2, 3)]


def test_points_lines_and_band_as_r() -> None:
    plot = SUBJECTS.plot.qq(LABS, "change", panels="group", band=True)
    for ax, name in zip(plot.axes, ARMS, strict=True):
        xy = points(ax)
        y = LABS[LABS["group"] == name]["change"].dropna()
        assert xy[:, 1].tolist() == sorted(y)
        np.testing.assert_allclose(xy[THREE, 0], want(name, "expected"))
        np.testing.assert_allclose(xy[THREE, 1], want(name, "value"))
        line = next(v for v in ax.lines if v.get_linewidth() == 1.1)
        np.testing.assert_allclose(
            line.get_ydata(), np.array(want(name, "line"))[[0, 2]]
        )
        edge = ax.collections[0].get_paths()[0].vertices
        for x, low in zip(xy[THREE, 0], want(name, "low"), strict=True):
            assert edge[np.isclose(edge[:, 0], x), 1].min() == pytest.approx(low)
        assert ax.get_title(loc="left") == f"{name} (n = {len(y)})"
        have = plot.numbers.query("group == @name")
        np.testing.assert_allclose(have["line"].iloc[THREE], want(name, "line"))
        np.testing.assert_allclose(have["low"].iloc[THREE], want(name, "low"))
    check_readable(plot)


def test_groups_and_who_is_missing() -> None:
    plot = SUBJECTS.plot.qq(LABS, "change")
    n = LABS.groupby("group")["change"].count()
    assert {f"{a} (n = {n[a]})" for a in ARMS} <= set(words(plot.figure))
    people = len(read("plot_people"))
    assert plot.notes[0].startswith(f"{people - n.sum()} of {people} subjects")
    check_readable(plot)


def test_log_axis_asks_for_a_lognormal_shape() -> None:
    data = made(50, 1).dropna()
    plot = ts.plot.qq(data, "y", y_axis="log")
    line = next(v for v in plot.axes.lines if v.get_linewidth() == 1.1)
    x, y = line.get_data()
    logs = np.log10(data["y"])
    np.testing.assert_allclose(np.log10(y), logs.mean() + logs.std() * x)
    with pytest.raises(InputError, match="log axis has no place"):
        ts.plot.qq(pd.DataFrame({"y": [0, 1]}), "y", y_axis="log")


@pytest.mark.parametrize("n", [0, 1, 2, 500])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_of_subjects(n: int, groups: int) -> None:
    data = made(n, groups)
    plot = ts.plot.qq(data, "y", by="arm" if n else None, band=True)
    check_readable(plot)
    assert len(points(plot.axes)) == max(n - 1, 0)


def test_equal_values_and_long_names() -> None:
    check_readable(ts.plot.qq(pd.DataFrame({"y": [2.0] * 9}), "y", band=True))
    data = made(30).assign(arm=lambda d: d["arm"] + " " + LONG)
    for more in ({"by": "arm"}, {"panels": "arm"}):
        check_readable(ts.plot.qq(data, "y", labels={"y": LONG}, **more))


def test_a_level_needs_a_band() -> None:
    with pytest.raises(InputError, match="confidence= needs band=True"):
        SUBJECTS.plot.qq(LABS, "change", confidence=0.9)
