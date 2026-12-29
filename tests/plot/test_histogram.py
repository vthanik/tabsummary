"""Histogram: the bars against a count with pandas, the curves against R."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, data, from_r
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError


def draw(table=None, value="age", **more):
    more = {"id": "id", "by": "group", "levels": {"group": ARMS}, **more}
    return ts.plot.histogram(data("people") if table is None else table, value, **more)


def bars(ax):
    return {
        (round(p.get_x(), 9), round(p.get_x() + p.get_width(), 9)): p.get_height()
        for p in ax.patches
        if p.get_gid()
    }


def curve(ax):
    (line,) = [v for v in ax.lines if v.get_gid() == "curve"]
    return line.get_data()


def count(values, edges):
    """How many lie in each bar, with the left end and without the right one."""
    found = pd.cut(values, sorted({e for pair in edges for e in pair}), right=False)
    return {(i.left, i.right): n for i, n in found.value_counts().items() if n}


def test_bars_are_the_counts_of_pandas():
    people = data("people")
    plot = draw(width=5)
    for ax, group in zip(plot.pages[0].axes, ARMS, strict=True):
        ages = people.loc[people["group"] == group, "age"]
        found = bars(ax)
        want = {
            k: pytest.approx(100 * n / len(ages)) for k, n in count(ages, found).items()
        }
        assert found == want
        assert sum(found.values()) == pytest.approx(100)
        assert ax.get_title(loc="left") == f"{group} (n = {len(ages)})"


def test_numbers_instead_of_percent():
    (ax,) = draw(by=None, levels=None, stats="n", width=4).pages[0].axes
    found = bars(ax)
    assert found == count(data("people")["age"], found)
    assert ax.get_ylabel() == "Number of subjects"


def test_all_groups_have_the_same_bars_and_axes():
    axes = draw().pages[0].axes
    assert (
        len({ax.get_xlim() for ax in axes}) == len({ax.get_ylim() for ax in axes}) == 1
    )
    starts = {a for ax in axes for a, _ in bars(ax)}
    steps = np.diff(sorted(starts))
    assert steps == pytest.approx(steps[0])


@pytest.mark.parametrize("kind", ["normal", "kernel"])
@pytest.mark.parametrize("stats", ["percent", "n"])
def test_curves_are_the_ones_of_r(kind, stats):
    (ax,) = draw(by=None, levels=None, curve=kind, stats=stats, width=5).pages[0].axes
    x, y = curve(ax)
    scale = 5 * (100 if stats == "percent" else len(data("people")))
    for at in ("55", "65", "75", "85"):
        r = from_r("age", "", at, kind)
        assert np.interp(float(at), x, y) == pytest.approx(scale * r, rel=2e-4)
    ages = data("people")["age"]
    assert (x[0], x[-1]) == (ages.min(), ages.max())


def test_a_bar_for_each_whole_number_stands_around_it():
    plot = draw(by=None, levels=None, width=1, stats="n")
    found = bars(plot.pages[0].axes[0])
    ages = data("people")["age"].value_counts()
    assert found == {(a - 0.5, a + 0.5): n for a, n in ages.items()}
    assert "Each bar = one integer value." in plot.notes


@pytest.mark.parametrize(
    ("values", "width"),
    [(np.arange(0, 100), 10), (np.arange(0, 1, 0.001), 0.1), ([5.0, 5.0, 5.0], 1)],
)
def test_width_is_a_round_number(values, width):
    plot = ts.plot.histogram(pd.DataFrame({"x": values}), "x")
    ((a, b), *_) = bars(plot.pages[0].axes[0])
    assert b - a == pytest.approx(width)


def test_a_value_at_the_edge_counts_once():
    table = pd.DataFrame({"x": [0.1, 0.2, 0.3, 0.6, 0.7]})
    for width in (0.1, 0.3):
        plot = ts.plot.histogram(table, "x", width=width, stats="n")
        assert plot.numbers["n"].sum() == 5
    found = plot.numbers.set_index("from")["n"].tolist()
    assert found == [2, 1, 2]


def test_panels_and_groups():
    people = data("people")
    plot = draw(panels="sex", width=5)
    titles = [ax.get_title(loc="left") for ax in plot.pages[0].axes]
    sizes = people.groupby(["group", "sex"]).size()
    assert titles == [f"{s}, {g} (n = {sizes[g, s]})" for g in ARMS for s in "FM"]


def test_what_cannot_be_seen_is_counted():
    plot = draw(x_axis={"min": 60}, width=5)
    young = int((data("people")["age"] < 60).sum())
    assert f"Not shown: {young} values outside the axis range." in plot.notes
    some = data("people").assign(age=lambda d: d["age"].where(d.index % 10 > 0))
    assert any("26 with no value" in n for n in draw(some).notes)


def test_polars_and_subject_data():
    study = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels={"group": ARMS}
    )
    plot = study.plot.histogram("age", width=5)
    assert bars(plot.pages[0].axes[1]) == bars(draw(width=5).pages[0].axes[1])


@pytest.mark.parametrize("count_", [0, 1, 2, 30])
@pytest.mark.parametrize("kind", ["normal", "kernel"])
def test_readable_with_few(count_, kind):
    plot = draw(data("people").head(count_), curve=kind)
    check_readable(plot)
    assert ("No values" in words(plot.pages[0])) == (count_ < 30)


def test_readable_with_eight_groups_and_many_panels():
    table = data("people")
    table["group"] = [f"A long name of a dose group {i % 8 + 1}" for i in table.index]
    check_readable(draw(table, levels=None))
    check_readable(draw(table, by=None, levels=None, panels="group"))
    labs = data("labs")
    check_readable(
        draw(labs[labs["week"] == 8], "value", panels="test", curve="kernel")
    )


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"width": 0}, "how wide a bar is"),
        ({"width": 0.01}, "3800 bars"),
        ({"curve": "line"}, "curve"),
        ({"stats": "mean"}, "stats"),
        ({"x_axis": "log"}, "no log axis"),
        ({"y_axis": {"min": 5}}, "start at 0"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)
