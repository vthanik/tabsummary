"""Bland-Altman plot: points as in the data, lines and bands as computed in R."""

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
THREE = {"lower limit": "lower", "mean difference": "bias", "upper limit": "upper"}


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / f"{name}.csv")


R = {
    (r["test"], r["element"]): float(r["value"])
    for r in csv.DictReader(
        (ROOT / "expected" / "plot_points.csv").read_text().splitlines()
    )
}
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
LABS = LABS.assign(start=LABS["value"] - LABS["change"])
BOTH = LABS.dropna(subset=["value", "start"])
ARMS = ["Placebo", "Low dose", "High dose"]
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)
figure = ts.plot.bland_altman


def made(n: int, groups: int = 2, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = np.round(rng.lognormal(3.2, 0.4, n), 1)
    y = np.round(x * rng.lognormal(0.1, 0.35, n), 1)
    y[n // 2 : n // 2 + 1] = np.nan
    arm = [f"Group {i % groups + 1}" for i in range(n)]
    return pd.DataFrame({"id": np.arange(n), "arm": arm, "x": x, "y": y})


def drawn(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def points(plot, panel=0) -> list:
    """Each point, as often as it is there."""
    return sorted(
        (round(float(x), 9), round(float(y), 9))
        for m in drawn(plot, "points", panel) for x, y in zip(m.x, m.y, strict=True)
    )  # fmt: skip


def line_heights(plot, panel=0) -> list:
    """In the units of the y axis."""
    page = plot._layout_of()
    one = page.plots[panel]
    scale = one.y.scale
    out = []
    for s in page.strokes:
        inside = one.left - 1 <= s.x <= one.left + one.wide
        if s.part == "lines" and inside and one.bottom <= s.y <= one.bottom + one.high:
            share = (s.y - one.bottom) / one.high
            out.append(scale.low + share * (scale.high - scale.low))
    return sorted(out)


def value(plot, statistic, panel="", group="All") -> float:
    rows = plot.results
    here = (rows["statistic"] == statistic) & (rows["group"] == group)
    return rows[here & (rows["panel"] == panel)]["value"].item()


def said(plot, part="lines") -> str:
    return " ".join(texts(plot._layout_of(), part)).replace("\N{MINUS SIGN}", "-")


def check_lines(plot, test: str, i: int = 0, panel: str = "") -> None:
    np.testing.assert_allclose(
        line_heights(plot, i), [R[test, k] for k in THREE.values()], rtol=1e-6
    )
    bands = [(float(m.y[0]), float(m.y2[0])) for m in drawn(plot, "bands", i)]
    want = [(R[test, f"{k} low"], R[test, f"{k} high"]) for k in THREE.values()]
    np.testing.assert_allclose(bands, want)
    printed = said(plot)
    for name, k in THREE.items():
        assert value(plot, name, panel) == pytest.approx(R[test, k])
        assert value(plot, f"{name} ci low", panel) == pytest.approx(
            R[test, f"{k} low"]
        )
        assert f"{name.capitalize()} {R[test, k]:.1f}" in printed
        assert f"({R[test, f'{k} low']:.1f}, {R[test, f'{k} high']:.1f})" in printed


# ---- the numbers


def test_points_and_lines_as_r():
    plot = SUBJECTS.plot.bland_altman(LABS, "value", "start")
    x, y = (BOTH["value"] + BOTH["start"]) / 2, BOTH["value"] - BOTH["start"]
    want = {(round(a, 9), round(b, 9)) for a, b in zip(x, y, strict=True)}
    assert set(points(plot)) == want
    check_lines(plot, "agree")
    assert value(plot, "sd") == pytest.approx(y.std())
    for name, n in BOTH.groupby("group").size().items():
        assert value(plot, "n", group=name) == n
        assert str(n) in texts(plot._layout_of(), "add_stats")
    assert value(plot, "n") == len(BOTH) == len(plot.numbers)
    assert faults(plot._layout_of()) == []


def test_percent_as_r():
    plot = figure(LABS, "value", "start", percent=True)
    check_lines_percent = {k: R["agree percent", v] for k, v in THREE.items()}
    for name, v in check_lines_percent.items():
        assert value(plot, name) == pytest.approx(v)
        assert f"{name.capitalize()} {v:.1f}%" in said(plot)
    assert plot._layout_of().plots[0].panel.y.label.endswith("(% of the mean)")


def test_each_panel_has_its_own_lines():
    plot = figure(LABS, "value", "start", panels="group", levels={"group": ARMS})
    headings = texts(plot._layout_of(), "panel_headings")
    for i, name in enumerate(ARMS):
        check_lines(plot, f"agree {name}", i, name)
        n = int((BOTH["group"] == name).sum())
        assert value(plot, "n", name) == n
        assert f"{name} (n = {n})" in headings
    assert faults(plot._layout_of()) == []


def test_the_numbers_are_in_the_library_of_the_data():
    names = ["panel", "group", "first", "second", "mean", "difference"]
    plot = figure(pl.from_pandas(made(9)), "x", "y")
    assert isinstance(plot.numbers, pl.DataFrame)
    assert plot.numbers.columns == names
    plot = figure(made(9), "x", "y", id="id")
    assert "subject" in plot.numbers.columns
    row = plot.numbers.iloc[0]
    assert row["difference"] == pytest.approx(row["first"] - row["second"])
    assert row["mean"] == pytest.approx((row["first"] + row["second"]) / 2)


def test_every_statistic_can_be_printed():
    plot = figure(made(20), "x", "y").add_stats("n", "mean difference", "sd")
    sd = made(20).eval("x - y").std()
    page = " ".join(texts(plot._layout_of(), "add_stats"))
    assert f"{sd:.2f}" in page or f"{sd:.1f}" in page
    assert "19" in page
    assert "Mean difference (95% CI)" in page


# ---- texts


def test_labels_with_the_same_unit_name_it_once():
    names = {"x": "Wrist (mmHg)", "y": "Arm (mmHg)"}
    panel = figure(made(9), "x", "y", labels=names)._layout_of().plots[0].panel
    assert panel.x.label == "Mean of Wrist and Arm (mmHg)"
    assert panel.y.label == "Wrist minus Arm (mmHg)"
    panel = figure(made(9), "x", "y", labels=names, percent=True)._layout_of()
    panel = panel.plots[0].panel
    assert panel.x.label == "Mean of Wrist and Arm (mmHg)"
    assert panel.y.label == "Wrist minus Arm (% of the mean)"
    names["y"] = "Arm (kPa)"
    panel = figure(made(9), "x", "y", labels=names)._layout_of().plots[0].panel
    assert panel.y.label == "Wrist (mmHg) minus Arm (kPa)"


def test_notes():
    data = pd.DataFrame({"a": [1, 2, 3, 5, None, 1], "b": [2, 2, 1, 5, 1, -1]})
    plot = figure(data, "a", "b", percent=True)
    assert plot.notes[0] == (
        "2 of 6 subjects are not shown: 1 with missing a, 1 with a mean of 0."
    )
    assert "n = 4." in " ".join(plot.notes)
    twice = pd.concat([made(20), made(20, seed=2)])
    said_ = " ".join(figure(twice, "x", "y", id="id").notes)
    assert "too narrow" in said_
    plot = figure(made(30), "x", "y").y_axis(limits=(None, 1))
    assert "Outside the range of the axes" in " ".join(plot.notes)
    assert "Upper limit" not in said(plot)
    assert faults(plot._layout_of()) == []


def test_a_note_tells_what_the_lines_are_while_they_are_shown():
    plot = figure(made(30), "x", "y", confidence=0.9)
    text = " ".join(plot.notes)
    assert "Lines = mean difference and limits of agreement" in text
    assert "with 90% CI" in text
    assert "Thin line = no difference." in text
    text = " ".join(plot.reflines(visible=False).notes)
    assert "Thin line" not in text
    plot = plot.lines(visible=False)
    assert "Lines =" not in " ".join(plot.notes)
    assert said(plot) == ""
    assert line_heights(plot) == []


def test_the_lines_and_bands_take_a_look():
    plot = figure(made(30), "x", "y").lines(color="firebrick", linewidth=2)
    looks = [s.look for s in plot._layout_of().strokes if s.part == "lines"]
    assert {k["color"] for k in looks} == {"firebrick"}
    assert {k["linewidth"] for k in looks} == {2}
    assert len({str(k["linestyle"]) for k in looks}) == 2
    wide = figure(made(30), "x", "y")._layout_of().plots[0].y.scale
    plot = figure(made(30), "x", "y").bands(visible=False)
    narrow = plot._layout_of().plots[0].y.scale
    assert drawn(plot, "bands") == []
    assert narrow.high < wide.high, "without bands the axis needs less room"


def test_a_limit_of_the_user_stands_beside_the_calculated_ones():
    plot = figure(made(60), "x", "y").add_refline(y=20, label="Largest difference")
    assert "Largest difference" in said(plot, "reflines")
    assert "Upper limit" in said(plot)
    assert "Thin line = no difference." in " ".join(plot.notes)
    assert faults(plot._layout_of()) == []


# ---- data that are not as usual


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4, 500])
@pytest.mark.parametrize("groups", [1, 8, 12])
def test_odd_numbers_of_subjects(n, groups):
    data = made(n, groups)
    if n == 500:
        data.loc[7, "y"] = 2000.0  # the three texts would lie on each other
    plot = figure(data, "x", "y", by="arm" if n else None)
    assert faults(plot._layout_of()) == []
    assert len(plot.numbers) == max(n - 1, 0)
    few = "Limits of agreement not calculated" in " ".join(plot.notes)
    assert few == (1 < n < 4)
    if n < 2:
        assert "No values" in texts(plot._layout_of())


def test_a_small_panel_has_no_lines_and_a_note_names_it():
    data = made(30)
    data.loc[data.index[2:], "arm"] = "Many"
    plot = figure(data, "x", "y", panels="arm")
    text = " ".join(plot.notes)
    assert "not calculated for Group 1, Group 2: fewer than 3 points." in text
    assert np.isnan(value(plot, "upper limit", "Group 1"))
    assert len(line_heights(plot, 2)) == 3


def test_equal_methods():
    plot = figure(made(30), "x", "x")
    assert value(plot, "mean difference") == 0
    assert drawn(plot, "bands") == [], "without a spread there is no interval"
    assert "NE" in said(plot)
    assert faults(plot._layout_of()) == []


def test_several_points_at_the_same_position():
    data = pd.concat([made(20)] * 3).assign(id=range(60))
    plot = figure(data, "x", "y")
    assert "Larger symbols = up to 3 points" in " ".join(plot.notes)
    assert len(points(plot)) == 19
    assert len(plot.numbers) == 57


@pytest.mark.parametrize("wide", ["89mm", 6.5, 10])
@pytest.mark.parametrize("fontsize", [5, 9, 12])
def test_long_names(wide, fontsize):
    data = made(30)
    data["arm"] += " " + LONG
    for more in ({"by": "arm"}, {"panels": "arm"}):
        plot = figure(data, "x", "y", labels={"x": LONG, "y": LONG}, **more)
        plot = plot.layout(width=wide, height=8).font(fontsize=fontsize)
        if (wide, fontsize) == ("89mm", 12):  # the numbers at the lines need more
            with pytest.raises(InputError, match=r"Write \.layout\(width="):
                plot._layout_of()
            plot = plot.layout(width=4.5)
        assert faults(plot._layout_of()) == []


def test_dates_and_text_are_errors():
    data = made(5).assign(day=pd.date_range("2024-01-01", periods=5))
    for column in ("day", "arm"):
        with pytest.raises(InputError, match="must be numeric"):
            figure(data, "x", column)


def test_errors_say_what_to_write():
    with pytest.raises(InputError, match="name a column with second"):
        figure(made(5), "x")
    below = made(5).assign(x=-3.0, y=-2.0)
    with pytest.raises(InputError, match="percent=True needs values above 0"):
        figure(below, "x", "y", percent=True)
    with pytest.raises(InputError, match="a difference can be 0 or below"):
        figure(made(5), "x", "y").y_axis(scale="log").save("never.png")
    with pytest.raises(InputError, match="total"):
        figure(made(5), "x", "y", total=True)


def test_a_log_axis_of_the_means():
    plot = figure(made(60), "x", "y").x_axis(scale="log")
    assert plot._layout_of().plots[0].x.scale.log
    assert faults(plot._layout_of()) == []


def test_highlighted_subjects():
    data = made(30).assign(mean=lambda d: (d.x + d.y) / 2, apart=lambda d: d.x - d.y)
    plot = figure(data, "x", "y").add_points(
        data[data["x"] > 30], x="mean", y="apart", label="High", marker="square"
    )
    assert "High" in texts(plot._layout_of(), "legend")
    assert faults(plot._layout_of()) == []


def test_labels_of_the_call_win_over_the_subject_data():
    people = ts.subject_data(
        read("plot_people"), id="id", by="group", labels={"group": "Old name"}
    )
    for labels, want in ((None, "Old name"), ({"group": "Arm"}, "Arm")):
        plot = people.plot.bland_altman(LABS, "start", "value", labels=labels)
        assert want in texts(plot._layout_of())
