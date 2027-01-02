"""QQ plot: places, line and limits as in R."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / f"{name}.csv")


R = {
    (r["test"], r["element"]): float(r["value"])
    for r in csv.DictReader(
        (ROOT / "expected" / "plot_points.csv").read_text().splitlines()
    )
}
ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)
THREE = [0, 19, -1]
figure = ts.plot.qq


def made(n: int, groups: int = 2, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    y = np.round(rng.lognormal(3.2, 0.4, n), 1)
    y[n // 2 : n // 2 + 1] = np.nan
    arm = [f"Group {i % groups + 1}" for i in range(n)]
    return pd.DataFrame({"id": np.arange(n), "arm": arm, "y": y})


def drawn(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def points(plot, panel=0) -> np.ndarray:
    xy = [
        (float(x), float(y))
        for m in drawn(plot, "points", panel) for x, y in zip(m.x, m.y, strict=True)
    ]  # fmt: skip
    return np.array(sorted(xy)).reshape(-1, 2)


def want(name: str, what: str) -> list[float]:
    return [R[f"qq {name}", f"{what}{i}"] for i in (1, 2, 3)]


def value(plot, statistic, group="All", panel="") -> float:
    rows = plot.results
    here = (rows["statistic"] == statistic) & (rows["group"] == group)
    return rows[here & (rows["panel"] == panel)]["value"].item()


# ---- the numbers


def test_points_lines_and_band_as_r():
    plot = SUBJECTS.plot.qq(LABS, "change", by="group", panels="group").bands()
    for i, name in enumerate(ARMS):
        xy = points(plot, i)
        y = LABS[LABS["group"] == name]["change"].dropna()
        assert xy[:, 1].tolist() == sorted(y)
        np.testing.assert_allclose(xy[THREE, 0], want(name, "expected"))
        np.testing.assert_allclose(xy[THREE, 1], want(name, "value"))
        (line,) = drawn(plot, "fit_lines", i)
        np.testing.assert_allclose(
            line.y[[0, -1]], np.array(want(name, "line"))[[0, 2]]
        )
        (band,) = drawn(plot, "bands", i)
        np.testing.assert_allclose(band.y[THREE], want(name, "low"))
        have = plot.numbers.query("group == @name")
        np.testing.assert_allclose(have["line"].iloc[THREE], want(name, "line"))
        np.testing.assert_allclose(have["conf_low"].iloc[THREE], want(name, "low"))
        for what, v in (("n", len(y)), ("mean", y.mean()), ("sd", y.std())):
            assert value(plot, what, name, name) == pytest.approx(v)
    assert faults(plot._layout_of()) == []


def test_groups_and_who_is_missing():
    plot = SUBJECTS.plot.qq(LABS, "change")
    n = LABS.groupby("group")["change"].count()
    printed = texts(plot._layout_of(), "add_stats")
    assert [str(n[a]) for a in ARMS] == [t for t in printed if t.isdigit()]
    people = len(read("plot_people"))
    assert plot.notes[0].startswith(f"{people - n.sum()} of {people} subjects")
    assert faults(plot._layout_of()) == []


def test_logarithms_check_for_a_lognormal_shape():
    data = made(50, 1).dropna()
    plot = figure(data, "y", log=True)
    (line,) = drawn(plot, "fit_lines")
    logs = np.log10(data["y"])
    np.testing.assert_allclose(np.log10(line.y), logs.mean() + logs.std() * line.x)
    assert plot._layout_of().plots[0].y.scale.log
    assert value(plot, "mean") == pytest.approx(logs.mean())
    assert "mean and SD of the base 10 logarithms." in " ".join(plot.notes)


def test_a_log_axis_alone_leaves_the_calculation_as_it_is():
    data = made(50, 1).dropna()
    one, two = figure(data, "y"), figure(data, "y").y_axis(scale="log")
    assert two._layout_of().plots[0].y.scale.log
    pd.testing.assert_frame_equal(one.numbers, two.numbers)
    assert "mean and SD of the values." in " ".join(two.notes)
    assert faults(two._layout_of()) == []


def test_values_without_a_logarithm_are_counted():
    data = pd.DataFrame({"y": [0, 1, 5, 10, -2, None, 4]})
    plot = figure(data, "y", log=True)
    assert len(plot.numbers) == 4
    note = " ".join(plot.notes)
    assert "1 with missing y, 2 with y of 0 or less" in note


def test_the_numbers_are_in_the_library_of_the_data():
    names = ["panel", "group", "expected", "value", "line", "conf_low", "conf_high"]
    plot = figure(pl.from_pandas(made(9)), "y")
    assert isinstance(plot.numbers, pl.DataFrame)
    assert plot.numbers.columns == names
    assert "subject" in figure(made(9), "y", id="id").numbers.columns


# ---- what is shown


def test_the_band_is_there_when_it_is_asked_for():
    plot = figure(made(60), "y", confidence=0.99)
    assert drawn(plot, "bands") == []
    assert "Band" not in " ".join(plot.notes)
    wide = plot.bands()
    assert len(drawn(wide, "bands")) == 1
    assert "Band = 99% pointwise limits" in " ".join(wide.notes)
    low = plot._layout_of().plots[0].y.scale.low
    assert wide._layout_of().plots[0].y.scale.low < low


def test_the_number_of_values_stands_once():
    assert "n = 59." in " ".join(figure(made(60), "y").notes)
    plot = figure(made(60), "y", panels="arm")
    assert "Group 1 (n = 29)" in texts(plot._layout_of(), "panel_labels")
    assert "n = " not in " ".join(plot.notes)
    page = figure(made(60), "y").add_stats("n", "mean", "sd")._layout_of()
    y = made(60)["y"]
    assert f"{y.mean():.1f}" in texts(page, "add_stats")


def test_groups_differ_in_color_symbol_and_name():
    plot = figure(made(60, 3), "y", by="arm")
    looks = {(m.group, m.own["color"], m.own["marker"]) for m in drawn(plot, "points")}
    assert len(looks) == len({c for _, c, _ in looks}) == len({m for *_, m in looks})
    plot = plot.group("Group 1", linestyle="dashed", marker="open circle")
    page = plot._layout_of()
    looks = [plot._looks().look(m.part, m.group, own=m.own) for m in page.plots[0].marks
             if m.part == "fit_lines"]  # fmt: skip
    assert [k["linestyle"] for k in looks] == ["dashed", "solid", "solid"]
    assert faults(plot._layout_of()) == []


# ---- data that are not as usual


@pytest.mark.parametrize("n", [0, 1, 2, 3, 500])
@pytest.mark.parametrize("groups", [1, 8, 12])
def test_odd_numbers_of_subjects(n, groups):
    plot = figure(made(n, groups), "y", by="arm" if n else None).bands()
    assert faults(plot._layout_of()) == []
    assert len(points(plot)) == len(plot.numbers) == max(n - 1, 0)
    if n < 2:
        assert "No values" in texts(plot._layout_of())
    assert ("No line can be calculated" in " ".join(plot.notes)) == (
        n == 2 or (n == 3 and groups > 1)
    )


def test_equal_values():
    plot = figure(pd.DataFrame({"y": [2.0] * 9}), "y").bands()
    assert value(plot, "sd") == 0
    assert faults(plot._layout_of()) == []


def test_a_line_beyond_the_axis_is_told_in_plain_words():
    data = pd.DataFrame({"y": [1.0, 1.1, 1.2, 1.3, 90]})
    said = " ".join(figure(data, "y").notes)
    assert "Outside the range of the axes: a part of the lines." in said


def test_one_far_value_does_not_make_the_axis_endless():
    data = pd.DataFrame({"y": [1.0, 1.1, 1.2, 1.3, 90]})
    scale = figure(data, "y").bands()._layout_of().plots[0].y.scale
    assert scale.low > -40


@pytest.mark.parametrize("wide", ["89mm", 5, 10])
@pytest.mark.parametrize("fontsize", [5, 9, 12])
def test_long_names(wide, fontsize):
    data = made(30).assign(arm=lambda d: d["arm"] + " " + LONG)
    for more in ({"by": "arm"}, {"panels": "arm"}):
        plot = figure(data, "y", labels={"y": LONG}, **more).font(fontsize=fontsize)
        assert faults(plot.layout(width=wide, height=8)._layout_of()) == []


def test_several_values_of_a_subject():
    twice = pd.concat([made(20), made(20, seed=2)])
    note = "Some subjects have more than one value."
    assert note in " ".join(figure(twice, "y", id="id").notes)
    assert note in " ".join(figure(twice, "y", id="id", panels="arm").notes)
    visits = twice.assign(visit=["One"] * 20 + ["Two"] * 20)
    plot = figure(visits, "y", id="id", panels="visit")
    assert note not in " ".join(plot.notes)


def test_errors_say_what_to_write():
    with pytest.raises(InputError, match="name a variable with y"):
        figure(made(5))
    with pytest.raises(InputError, match="must be numeric"):
        figure(made(5), "arm")
    with pytest.raises(InputError, match="is a proportion"):
        figure(made(5), "y", confidence=95)
    with pytest.raises(InputError, match="band"):
        figure(made(5), "y", band=True)
    with pytest.raises(InputError, match="quantiles can be 0 or below"):
        figure(made(5), "y").x_axis(scale="log")
