"""Figures from the user's own numbers: what is drawn is what was given."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._measure import plain

WEEKS = [0, 4, 8, 12]
ROWS = [
    {"week": w, "arm": a, "sex": s, "y": 50 - w * k, "low": 45 - w * k,
     "high": 58 - w * k, "n": 80 - w}
    for s in ("Women", "Men") for k, a in enumerate(["Placebo", "Drug"], 1)
    for w in WEEKS
]  # fmt: skip
BOTH = pd.DataFrame(ROWS)
ONE = BOTH[BOTH["sex"] == "Women"].reset_index(drop=True)


def start(data=ONE, **more):
    return ts.plot.Figure(data, **{"x": "week", "by": "arm", **more})


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


@pytest.mark.parametrize("make", [pd.DataFrame, pl.DataFrame])
def test_lines_are_the_numbers_of_the_user(make):
    data = make([r for r in ROWS if r["sex"] == "Women"][::-1])
    plot = start(data).add_line(y="y", low="low", high="high")
    for m in marks(plot, "lines"):
        own = ONE[ONE["arm"] == m.group]
        assert [*m.x] == WEEKS and [*m.y] == [*own["y"]]
    for m in marks(plot, "bands"):
        own = ONE[ONE["arm"] == m.group]
        assert [*m.y] == [*own["low"]] and [*m.y2] == [*own["high"]]
    assert isinstance(plot.numbers, make)
    assert len(plot.numbers) == 8 and "low" in plot.numbers.columns


def test_groups_have_one_order_everywhere():
    plot = start(levels={"arm": ["Placebo", "Drug"]}).add_line(y="y")
    plot = plot.add_table(text="n", label="Subjects").legend("top")
    page = plot._layout_of()
    legend = [t for t in texts(page, "legend") if t in ("Placebo", "Drug")]
    below = [t for t in texts(page, "axis_table") if t in ("Placebo", "Drug")]
    assert legend == below == ["Placebo", "Drug"]
    assert [m.group for m in marks(plot, "lines")] == ["Placebo", "Drug"]
    natural = start().add_line(y="y")
    assert [m.group for m in marks(natural, "lines")] == ["Drug", "Placebo"]


def test_a_color_belongs_to_a_name_in_every_panel():
    data = BOTH[(BOTH["sex"] == "Women") | (BOTH["arm"] == "Placebo")]
    plot = start(data, panels="sex").add_line(y="y")
    colors = {
        (p.panel.name, m.group): m.own["color"]
        for p in plot._layout_of().plots for m in p.marks
    }  # fmt: skip
    assert colors["Men", "Placebo"] == colors["Women", "Placebo"]
    assert colors["Women", "Drug"] != colors["Women", "Placebo"]


def test_a_missing_value_is_a_gap_and_not_a_line():
    data = ONE.assign(y=ONE["y"].where(ONE["week"] != 4))
    (first, _) = marks(start(data).add_line(y="y"), "lines")
    assert np.isnan(first.y[1]) and np.isfinite(first.y[[0, 2, 3]]).all()


def test_bars_of_groups_stand_beside_each_other_with_their_intervals():
    data = ONE.assign(visit="Week " + ONE["week"].astype(str))
    plot = start(data, x="visit").add_bars(y="y", low="low", high="high")
    page = plot._layout_of()
    assert texts(page, "tick_labels")[-4:] == ["Week 0", "Week 4", "Week 8", "Week 12"]
    first, second = marks(plot, "bars")
    assert np.all(first.x2 <= second.x + 1e-9) and np.all(first.y == 0)
    for bar, line in zip((first, second), marks(plot, "error_bars"), strict=True):
        assert line.x == pytest.approx((bar.x + bar.x2) / 2)
        assert np.all((line.y < bar.y2) & (bar.y2 < line.y2))


def test_dates_are_read_as_dates():
    days = [dt.date(2024, m, 1) for m in range(1, 7)]
    plot = ts.plot.Figure(pl.DataFrame({"day": days, "y": range(6)}), x="day")
    plot = plot.add_line(y="y").add_refline(x=dt.date(2024, 3, 1), label="Cut-off")
    page = plot._layout_of()
    assert "Cut-off" in texts(page, "reflines") and faults(page) == []
    assert plot.numbers["x"].to_list()[0] == days[0]


def test_other_data_and_lists_in_one_figure():
    more = pd.DataFrame({"week": [2, 6], "y": [44, 40]})
    plot = start().add_line(y="y").add_points(more, y="y", label="Extra")
    plot = plot.add_line(x=[0, 12], y=[30, 30], label="Limit", linestyle="dashed")
    page = plot._layout_of()
    assert {"Extra", "Limit", "Drug", "Placebo"} <= {*texts(page, "legend")}
    assert [[*m.x] for m in marks(plot, "points")] == [[2, 6]]


def test_a_place_is_what_the_axis_shows():
    data = ONE.assign(visit="Week " + ONE["week"].astype(str))
    plot = start(data, x="visit").add_line(y="y")
    plot = plot.add_refline(x="Week 8", label="here").add_shading(
        x=("Week 0", "Week 4")
    )
    page = plot.add_text("p = 0.03", x="Week 12", y=40)._layout_of()
    assert "p = 0.03" in texts(page, "data_labels")
    ref = next(s for s in page.strokes if s.part == "reflines")
    where = page.plots[0].at(2.0, 40)[0]
    assert ref.x == ref.x2 == pytest.approx(where)
    with pytest.raises(InputError, match="Week 9"):
        plot.add_refline(x="Week 9")


def test_a_log_axis():
    data = pd.DataFrame({"h": [1, 2, 4, 8], "c": [100.0, 30.0, 3.0, 0.4]})
    plot = ts.plot.Figure(data, x="h").add_line(y="c").y_axis(scale="log")
    page = plot._layout_of()
    assert {"1", "10", "100"} <= {*texts(page, "tick_labels")}
    side = page.plots[0].y.scale
    assert side(10) - side(1) == pytest.approx(side(100) - side(10))
    with pytest.raises(InputError, match="no place on a log axis"):
        ts.plot.Figure(data.assign(c=[0, 1, 2, 3]), x="h").add_line(y="c").y_axis(
            scale="log"
        )._layout_of()


@pytest.mark.parametrize(
    ("make", "says"),
    [
        (lambda: start().add_line(y="yy"), "yy"),
        (lambda: start(by=None).add_line(y="y"), "two rows at one place"),
        (lambda: start().add_line(y="y", low="low"), "belong together"),
        (lambda: start().add_line([1, 2], y="y"), "the first is a data frame"),
        (lambda: start().add_line(y=[1, 2], x=[1]), "Each y needs its x"),
        (lambda: ts.plot.Figure().add_line(y="y"), "give a data frame"),
        (lambda: ts.plot.Figure(ONE).add_line(y="y"), "name the variable with the"),
        (lambda: start(levels={"arm": ["Drug"]}), "also holds 'Placebo'"),
        (lambda: start().add_table(text="N"), "N"),
        (lambda: start().add_line(y="y", panel="Men"), "has no panels"),
    ],
)
def test_wrong_words(make, says):
    with pytest.raises(InputError, match=says):
        make()


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize("x", ["week", "day"])
def test_the_axes_can_be_set_before_the_first_numbers(x):
    """An empty figure has no range yet, and that is no reason for a warning."""
    days = ONE.assign(day=pd.to_datetime("2024-01-01") + pd.to_timedelta(ONE.week, "D"))
    empty = start(days, x=x).x_axis(label="Weeks").grid()
    assert "Weeks" in texts(empty._layout_of())
    full = empty.add_line(y="y")
    [plot] = full._layout_of().plots
    assert faults(full._layout_of()) == []
    assert all(0 <= v <= 1 for m in plot.marks for v in plot.x.scale(m.x))


def test_the_ticks_of_bars_stand_below_the_bars():
    """Bars at 0, 10 and 21 have no tick at -5 or 25."""
    few = pd.DataFrame({"day": [0, 10, 21], "y": [40, 100, 200]})
    bars = ts.plot.Figure(few, x="day").add_bars(y="y")
    assert bars._layout_of().plots[0].x.places == [0, 10, 21]
    many = pd.DataFrame({"day": range(40), "y": 1})
    crowd = ts.plot.Figure(many, x="day").add_bars(y="y")
    assert len(crowd._layout_of().plots[0].x.places) < 12


def test_a_figure_says_if_groups_cannot_be_told_apart():
    def many(n):
        data = pd.DataFrame({"g": [f"{i:03d}" for i in range(n)] * 2, "y": 1.0})
        data["x"] = [0] * n + [1] * n
        return ts.plot.Figure(data, x="x", by="g").add_line(y="y").layout(height=30)

    said = "70 groups are too many to tell all of them apart: some have the same look."
    assert said in many(70).notes
    assert not [n for n in many(20).notes if "too many" in n]
    assert said not in many(70).legend(visible=False).notes


def test_a_list_of_numbers_gives_the_axis_no_name() -> None:
    plot = ts.plot.Figure().add_line(x=[0, 1], y=[1, 2])
    assert texts(plot._layout_of(), "axis_labels") == []
    named = ts.plot.Figure().x_axis(label="Week").add_line(x=[0, 1], y=[1, 2])
    assert texts(named._layout_of(), "axis_labels") == ["Week"]


def rows_below(plot):
    """The rows below the axis, from the top: [name, number, number, ...]."""
    found = {}
    for t in plot._layout_of().texts:
        if t.part == "axis_table":
            found.setdefault(round(t.y), []).append((t.x, plain(t.line)))
    return [[s for _, s in sorted(found[y])] for y in sorted(found, reverse=True)]


AGES = pd.DataFrame(
    {"id": range(12), "arm": ["A", "B", "B"] * 4, "age": range(30, 42),
     "visit": ["V1", "V2"] * 6}
)  # fmt: skip


def test_a_table_with_its_own_rows_leaves_the_others_as_they_are():
    plot = ts.plot.boxplot(AGES, "age", by="arm", id="id")
    assert rows_below(plot) == [["n", "4", "8"]]
    mine = pd.DataFrame({"arm": ["A", "B"] * 2, "row": ["u", "u", "v", "v"],
                         "t": ["1", "2", "3", "4"]})  # fmt: skip
    new = plot.add_table(mine, text="t", x="arm", by="row")
    want = [["n", "4", "8"], ["t"], ["u", "1", "2"], ["v", "3", "4"]]
    assert rows_below(new) == want


def test_no_row_gets_the_names_of_another_table():
    plot = ts.plot.boxplot(AGES, "age", x="visit", by="arm", id="id")
    before = rows_below(plot)
    assert [r[0] for r in before] == ["Number of subjects", "A", "B"]
    mine = pd.DataFrame({"visit": ["V1", "V2"] * 2, "row": ["u", "u", "v", "v"],
                         "t": ["1", "2", "3", "4"]})  # fmt: skip
    new = plot.add_table(mine, text="t", x="visit", by="row")
    added = [["t"], ["u", "1", "2"], ["v", "3", "4"]]
    assert rows_below(new) == [*before, *added]
    more = new.axis_table("n", "mean", "t")
    assert [r[0] for r in rows_below(more)].count("u") == 1
