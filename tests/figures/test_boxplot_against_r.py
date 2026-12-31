"""Box plot of the public study: each edge, line and point against the numbers of R."""

from __future__ import annotations

from functools import cache
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
WEEKS = [0, 2, 4, 6, 8, 12, 16, 20, 24, 26]


def data(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def from_r(group, week, stat):
    return r_numbers()["visits", group, str(week), stat]


def alt():
    labs = data("labs")
    return labs[labs["test"].str.startswith("Alanine")]


def draw(table=None, value="value", **more):
    said = {"x": "week", "id": "id", "by": "group", "levels": {"group": ARMS}}
    return ts.plot.boxplot(alt() if table is None else table, value, **{**said, **more})


def drawn(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def places(plot, part):
    """The marks of a part by group and week, so that every place is looked at."""
    for m in drawn(plot, part):
        assert m.about is not None
        for i, week in enumerate(m.about):
            yield m, i, m.group, int(week)


def test_the_boxes_are_the_ones_of_r():
    plot = draw().means()
    seen = 0
    for m, i, group, week in places(plot, "boxes"):
        assert m.y[i] == pytest.approx(from_r(group, week, "q1"))
        assert m.y2[i] == pytest.approx(from_r(group, week, "q3"))
        seen += 1
    assert seen == len(ARMS) * len(WEEKS)
    for part, stat in (("medians", "median"), ("means", "mean")):
        for m, i, group, week in places(plot, part):
            assert m.y[i] == pytest.approx(from_r(group, week, stat))
    ends = {}
    for m, i, group, week in places(plot, "whiskers"):
        ends.setdefault((group, week), []).append(m.y2[i])
    assert len(ends) == seen
    for (group, week), found in ends.items():
        assert min(found) == pytest.approx(from_r(group, week, "whisker_low"))
        assert max(found) == pytest.approx(from_r(group, week, "whisker_high"))
    beyond = pd.Series([(g, w) for _, _, g, w in places(plot, "outliers")])
    for group in ARMS:
        for week in WEEKS:
            want = from_r(group, week, "outliers")
            assert (beyond == (group, week)).sum() == want


@pytest.mark.parametrize("engine", ["pandas", "polars"])
@pytest.mark.parametrize("rule", ["1.5 iqr", "min, max", "p5, p95"])
def test_the_numbers_are_the_ones_of_r(rule, engine):
    table = alt() if engine == "pandas" else pl.from_pandas(alt())
    numbers = draw(table, whiskers=rule).numbers
    rows = numbers.to_dicts() if engine == "polars" else numbers.to_dict("records")
    assert len(rows) == len(ARMS) * len(WEEKS)
    ends = ("whisker_low", "whisker_high") if rule == "1.5 iqr" else rule.split(", ")
    for row in rows:
        group, week = row["group"], int(row["x"])
        for word in ("q1", "median", "q3", "mean"):
            assert row[word] == pytest.approx(from_r(group, week, word))
        for word, stat in zip(("low", "high"), ends, strict=True):
            assert row[word] == pytest.approx(from_r(group, week, stat))
        assert row["beyond"] == 0 or rule != "min, max"


def test_the_notches_are_the_ones_of_r():
    plot = draw(notches=True)
    seen = 0
    for m in drawn(plot, "boxes"):
        group, week = m.group, int(m.about[0])
        half, middle = (from_r(group, week, w) for w in ("notch", "median"))
        low, high = (from_r(group, week, w) for w in ("q1", "q3"))
        for end in np.clip([middle - half, middle + half], low, high):
            assert np.abs(m.y - end).min() < 1e-6
        seen += 1
    assert seen == len(ARMS) * len(WEEKS)


def test_each_value_is_one_point():
    found = np.concatenate([m.y for m in drawn(draw().points(), "points")])
    assert np.sort(found) == pytest.approx(np.sort(alt()["value"].dropna()))


def test_hidden_values_are_as_many_as_in_r():
    count = sum(from_r(g, w, "outliers") for g in ARMS for w in WEEKS)
    plot = draw().outliers(visible=False)
    assert f"Not shown: {count:g} values beyond the whiskers." in plot.notes


def test_one_box_for_each_group():
    people = data("people")
    plot = draw(people, "age", x=None).means()
    page = plot._layout_of()
    assert [t for t in texts(page, "tick_labels") if t in ARMS] == ARMS
    for m in drawn(plot, "medians"):
        ages = people.loc[people["group"] == m.group, "age"]
        assert (m.x[0] + m.x2[0]) / 2 == pytest.approx(ARMS.index(m.group))
        assert m.y[0] == ages.median()
    assert texts(page, "axis_table") == ["n", "86", "96", "72"]


def test_visits_too_near_get_equal_distances():
    plot = draw(data("drug"), x="hour", levels={"group": ARMS[1:]})
    a, b = drawn(plot, "medians")
    middles = (a.x + a.x2 + b.x + b.x2) / 4
    assert np.diff(middles) == pytest.approx(np.ones(len(middles) - 1))
    assert "The axis of hour is not drawn to scale." in plot.notes


@pytest.mark.parametrize(
    "more", [{}, {"where": {"week": [0, 8]}}, {"panels": "group"}, {"x": None}]
)
def test_boxes_never_cover_each_other(more):
    table = alt()[alt()["week"] == 0] if "x" in more else alt()
    page = draw(table, **more)._layout_of()
    for plot in page.plots:
        edges = sorted(
            pair for m in plot.marks if m.part == "boxes" and m.shape == "bars"
            for pair in zip(m.x, m.x2, strict=True)
        )  # fmt: skip
        assert edges and all(a[1] < b[0] for a, b in pairwise(edges))


def test_the_subjects_of_a_study_have_the_same_boxes():
    study = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels={"group": ARMS}
    )
    labs = pl.from_pandas(alt().drop(columns="group"))
    found = study.plot.boxplot(labs, "value", x="week").numbers.to_dicts()
    want = draw().numbers.to_dict("records")
    assert [r["median"] for r in found] == [r["median"] for r in want]
    assert [r["n"] for r in found] == [r["n"] for r in want]


@pytest.mark.parametrize("count", [0, 1, 60])
@pytest.mark.parametrize("x", [None, "week"])
def test_few_rows_are_no_mistake(count, x):
    table = alt() if x else data("people")
    plot = draw(table.head(count), "value" if x else "age", x=x)
    assert faults(plot._layout_of()) == []


def test_eight_groups_with_long_names_have_room():
    people = data("people")
    people["group"] = [f"A long name of a dose group {i % 8 + 1}" for i in people.index]
    labs = alt().drop(columns="group").merge(people[["id", "group"]])
    some = draw(labs, levels=None, where={"week": [0, 8]}).legend("right")
    for plot in (
        draw(people, "age", x=None, levels=None),
        draw(labs, levels=None),
        some,
    ):
        assert faults(plot._layout_of()) == []


def test_several_values_of_a_subject_need_the_visits():
    with pytest.raises(InputError, match=r"Choose one row with where=.*x="):
        draw(x=None)
