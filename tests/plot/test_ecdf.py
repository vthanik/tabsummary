"""Cumulative distribution: each step against a direct count in pandas."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from odd import LONG, made, read
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs").query("test.str.startswith('Alanine')")
WEEK = LABS[LABS["week"] == 2]
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)


def height(line, at: float) -> float:
    """What the eye reads at a place of a step line."""
    x, y = line.get_data()
    if line.get_drawstyle() == "steps-post":
        return y[np.searchsorted(x, at, "right") - 1]
    return y[np.searchsorted(x, at, "left")]


def curves(ax):
    return [v for v in ax.lines if v.get_drawstyle().startswith("steps")]


@pytest.mark.parametrize("count", ["at or below", "at or above"])
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_every_height_is_a_count(count: str, engine: str) -> None:
    data = WEEK if engine == "pandas" else pl.from_pandas(WEEK)
    plot = SUBJECTS.plot.ecdf(data, "change", count=count, x_lines=[-5, 5], total=True)
    seen = words(plot.figure)
    groups = {n: WEEK[WEEK["group"] == n] for n in ARMS} | {"Total": WEEK}
    lines = curves(plot.axes)
    assert len(lines) == 4
    for line, (name, one) in zip(lines, groups.items(), strict=True):
        y = one["change"].dropna()
        for at in [-60, *y.unique(), -5, 5, 0.5, 99]:
            hit = y <= at if count == "at or below" else y >= at
            low, high = plot.axes.get_xlim()
            if low < at < high:
                assert height(line, at) == pytest.approx(100 * hit.mean())
        place = seen.index(name)
        assert seen[place + 1] == str(len(y))
        for i, at in enumerate((-5, 5)):
            n = ((y <= at) if count == "at or below" else (y >= at)).sum()
            assert seen[place + 2 + i] == f"{n} ({100 * n / len(y):.1f}%)"
        assert line.get_xdata()[0] <= low and line.get_xdata()[-1] >= high
        assert sorted(line.get_ydata()[[0, -1]]) == [0, 100]
    check_readable(plot)


def test_numbers_and_who_is_missing() -> None:
    plot = SUBJECTS.plot.ecdf(WEEK, "change")
    y = WEEK[WEEK["group"] == "Placebo"]["change"].dropna()
    want = y.value_counts().sort_index().cumsum()
    have = plot.numbers.query("group == 'Placebo'")
    assert have["value"].to_list() == want.index.to_list()
    assert have["count"].to_list() == want.to_list()
    people, n = read("plot_people"), WEEK["change"].notna().sum()
    assert plot.notes[0].startswith(f"{len(people) - n} of {len(people)} subjects")


def test_panels() -> None:
    data = LABS[LABS["week"].isin([2, 8, 24])]
    plot = SUBJECTS.plot.ecdf(data, "change", panels="week")
    for ax, week in zip(plot.axes, (2, 8, 24), strict=True):
        one = data[data["week"] == week]
        n = one["change"].notna().sum()
        assert ax.get_title(loc="left") == f"{week} (n = {n})"
        for line, name in zip(curves(ax), ARMS, strict=True):
            y = one[one["group"] == name]["change"].dropna()
            assert height(line, 3) == pytest.approx(100 * (y <= 3).mean())
    seen = words(plot.figure)
    n = data.dropna(subset="change").groupby("group")["id"].nunique()
    assert seen[seen.index("Placebo") + 1] == str(n["Placebo"])
    check_readable(plot)


def test_one_value_of_each_subject() -> None:
    with pytest.raises(InputError, match="subject 701-1015 has several rows"):
        SUBJECTS.plot.ecdf(LABS, "change")


@pytest.mark.parametrize("n", [0, 1, 2, 500])
@pytest.mark.parametrize("groups", [1, 8])
@pytest.mark.parametrize("scale", ["linear", "log"])
def test_odd_numbers_of_subjects(n: int, groups: int, scale: str) -> None:
    data = made(n, groups)
    plot = ts.plot.ecdf(
        data, "y", by="arm" if n else None, x_axis=scale, x_lines={20: "A"}
    )
    check_readable(plot)
    known = data.dropna(subset="y")
    assert len(curves(plot.axes)) == known["arm"].nunique()


def test_long_names() -> None:
    data = made(30).assign(arm=lambda d: d["arm"] + " " + LONG)
    for more in ({"by": "arm"}, {"panels": "arm"}):
        check_readable(ts.plot.ecdf(data, "y", labels={"y": LONG}, **more))


def test_errors_say_what_to_write() -> None:
    with pytest.raises(InputError, match="at or below"):
        ts.plot.ecdf(made(5), "y", count="below")
    with pytest.raises(InputError, match="log axis has no place"):
        ts.plot.ecdf(pd.DataFrame({"y": [0, 1]}), "y", x_axis="log")
