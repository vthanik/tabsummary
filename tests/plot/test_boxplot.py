"""Boxes: each edge, line and point against the numbers of R."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, data, from_r, has_r
from matplotlib.colors import to_hex
from matplotlib.patches import PathPatch
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import styles

WEEKS = [0, 2, 4, 6, 8, 12, 16, 20, 24, 26]


def alt():
    labs = data("labs")
    return labs[labs["test"].str.startswith("Alanine")]


def draw(table=None, value="value", **more):
    more = {
        "time": "week", "id": "id", "by": "group", "levels": {"group": ARMS}, **more,
    }  # fmt: skip
    return ts.plot.boxplot(alt() if table is None else table, value, **more)


def boxes(ax, groups=ARMS):
    """Each box with everything that belongs to it, in the order of the axis."""
    fill = {look.fill: name for name, look in styles(groups).items()}
    out = []
    for one in ax.patches:
        if not isinstance(one, PathPatch):
            continue
        xy = one.get_path().vertices
        x = (xy[:, 0].min() + xy[:, 0].max()) / 2
        half = 1.001 * (xy[:, 0].max() - xy[:, 0].min()) / 2
        near = [
            line for line in ax.lines
            if len(line.get_xdata()) and np.nanmax(abs(line.get_xdata() - x)) <= half
        ]  # fmt: skip
        parts = {
            k: [v for v in near if v.get_gid() == k] for k in ("whiskers", "medians")
        }
        ends = [v for line in parts["whiskers"] for v in line.get_ydata()]
        marks = {v.get_marker(): v.get_ydata() for v in near if v.get_ls() == "None"}
        (middle,) = {float(v) for v in parts["medians"][0].get_ydata()}
        out.append(
            {
                "x": x, "group": fill[to_hex(one.get_facecolor()).upper()],
                "q1": xy[:, 1].min(), "q3": xy[:, 1].max(), "median": middle,
                "whisker_low": min(ends), "whisker_high": max(ends),
                "mean": marks["D"][0] if "D" in marks else None,
                "outliers": len(marks.get("o", ())), "notch": np.sort(xy[:, 1]),
            }
        )  # fmt: skip
    return sorted(out, key=lambda b: b["x"])


def with_places(found):
    """The group and the week of each box, from the order."""
    assert len(found) == 3 * len(WEEKS)
    for i, box in enumerate(found):
        assert box["group"] == ARMS[i % 3]
        yield box, box["group"], str(WEEKS[i // 3])


def test_boxes_are_the_ones_of_r():
    for box, group, week in with_places(boxes(draw().pages[0].axes[0])):
        for name in (
            "q1", "median", "q3", "mean", "whisker_low", "whisker_high", "outliers",
        ):  # fmt: skip
            assert has_r("visits", group, week, name)
            assert box[name] == pytest.approx(from_r("visits", group, week, name))
        assert abs(box["x"] - float(week)) < 1


@pytest.mark.parametrize("rule", ["min, max", "p5, p95"])
def test_other_ends_of_the_lines(rule):
    plot = draw(whiskers=rule)
    for box, group, week in with_places(boxes(plot.pages[0].axes[0])):
        low, high = (from_r("visits", group, week, n) for n in rule.split(", "))
        assert (box["whisker_low"], box["whisker_high"]) == pytest.approx((low, high))
        assert (box["outliers"] == 0) or rule == "p5, p95"


def test_notches():
    plot = draw(notches=True, whiskers="min, max")
    for box, group, week in with_places(boxes(plot.pages[0].axes[0])):
        half = from_r("visits", group, week, "notch")
        ends = np.clip(box["median"] + np.array([-half, half]), box["q1"], box["q3"])
        for end in ends:
            assert min(abs(box["notch"] - end)) < 1e-6


def test_every_value_as_a_point():
    ax = draw(points="all").pages[0].axes[0]
    drawn = np.concatenate([v.get_ydata() for v in ax.lines if v.get_marker() == "o"])
    assert np.sort(drawn) == pytest.approx(np.sort(alt()["value"].dropna()))


def test_values_that_are_not_drawn_are_counted():
    count = sum(from_r("visits", g, str(w), "outliers") for g in ARMS for w in WEEKS)
    assert (
        f"Not shown: {count:g} values beyond the whiskers." in draw(points=False).notes
    )


def test_one_box_for_each_group():
    ax = draw(data("people"), "age", time=None).pages[0].axes[0]
    names = [t.get_text() for t in ax.get_xticklabels()]
    assert names == ARMS
    for i, box in enumerate(boxes(ax)):
        ages = data("people").query("group == @box['group']")["age"]
        assert (box["x"], box["group"]) == (pytest.approx(i), ARMS[i])
        assert box["median"] == ages.median()
        assert box["mean"] == pytest.approx(ages.mean())
    assert {"86", "96", "72"} <= set(words(ax.figure))


def test_few_values_are_points():
    table = data("people")
    few = pd.concat(
        [table[table.group == "Placebo"].head(4), table[table.group != "Placebo"]]
    )
    plot = draw(few, "age", time=None)
    ax = plot.pages[0].axes[0]
    assert [b["group"] for b in boxes(ax)] == ARMS[1:]
    points = [v for v in ax.lines if v.get_marker() == "o" and max(v.get_xdata()) < 0.5]
    assert sorted(points[0].get_ydata()) == sorted(few["age"].head(4))
    assert (
        "1 group has fewer than 5 values; individual values are shown "
        "instead of a box." in plot.notes
    )


def test_visits_close_together_get_equal_distances():
    plot = draw(data("drug"), time="hour", levels={"group": ARMS[1:]})
    found = boxes(plot.pages[0].axes[0], ARMS[1:])
    middles = [
        (a["x"] + b["x"]) / 2 for a, b in zip(found[::2], found[1::2], strict=True)
    ]
    assert np.diff(middles) == pytest.approx(1)
    assert "The axis of hour is not drawn to scale." in plot.notes
    assert plot.numbers["time"].nunique() == len(middles)


def test_boxes_never_cover_each_other():
    for more in ({}, {"where": {"week": [0, 8]}}, {"panels": "group"}):
        for ax in draw(**more).pages[0].axes:
            edges = sorted(
                (p.get_path().vertices[:, 0].min(), p.get_path().vertices[:, 0].max())
                for p in ax.patches
            )
            assert all(a[1] < b[0] for a, b in pairwise(edges))


def test_a_shorter_axis_is_told():
    plot = draw(y_axis={"max": 30})
    high = [from_r("visits", g, str(w), "whisker_high") for g in ARMS for w in WEEKS]
    beyond = sum(v > 30 for v in high)
    assert f"{beyond} boxes extend beyond the axis range." in plot.notes
    assert any(n.startswith("Values: ") for n in plot.notes)


def test_polars_and_subject_data():
    study = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels={"group": ARMS}
    )
    labs = pl.from_pandas(alt().drop(columns="group"))
    a, b = (boxes(p.pages[0].axes[0]) for p in
            (study.plot.boxplot(labs, "value", time="week"), draw()))  # fmt: skip
    assert [x["median"] for x in a] == [x["median"] for x in b]


@pytest.mark.parametrize("count", [0, 1, 60])
@pytest.mark.parametrize("time", [None, "week"])
def test_readable_with_few(count, time):
    table = alt() if time else data("people")
    check_readable(draw(table.head(count), "value" if time else "age", time=time))


def test_readable_with_eight_groups():
    table = data("people")
    table["group"] = [f"A long name of a dose group {i % 8 + 1}" for i in table.index]
    labs = alt().drop(columns="group").merge(table[["id", "group"]])
    check_readable(draw(table, "age", time=None, levels=None))
    check_readable(draw(labs, levels=None))
    check_readable(draw(labs, levels=None, where={"week": [0, 8]}, legend="right"))


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"whiskers": "2 iqr"}, "whiskers"),
        ({"points": "some"}, "points"),
        ({"time": None, "apart": "End"}, "needs time="),
        ({"time": None}, "Choose one row with where="),
        ({"x_axis": "log"}, "without a log scale"),
        ({"size": (2.2, 3)}, "no room side by side"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_words_of_the_axis_of_groups():
    for more in ({"x_axis": {"max": 2}}, {"x_lines": 1}):
        with pytest.raises(InputError, match="shows the groups"):
            draw(data("people"), "age", time=None, **more)


def test_columns_beside_each_other_need_visits():
    with pytest.raises(InputError, match=r"beside= needs time=, the column with"):
        draw(data("people"), "age", time=None, beside=True)
