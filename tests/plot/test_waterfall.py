"""Waterfall plot: each bar is read back from the drawing and counted in pandas."""

from __future__ import annotations

import re
from itertools import pairwise

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.colors import to_hex
from matplotlib.patches import Rectangle
from patients import best, people, response
from reading import check_readable, drawn, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot._colors import RESPONSES, brightness

SUBJECTS = people()
BEST = best(SUBJECTS)
RESPONSE = response(BEST)
COLOR = {"data": RESPONSE, "value": "resp", "where": {"param": "BOR"}}


def bars(ax):
    """Height and color of every bar, from left to right."""
    found = [p for p in ax.patches if isinstance(p, Rectangle)]
    found.sort(key=lambda p: p.get_x())
    return [(p.get_height(), to_hex(p.get_facecolor()).upper()) for p in found]


def draw(data=BEST, subjects=SUBJECTS, **more):
    more = {"color": COLOR, **more}
    return ts.subject_data(subjects, id="id", by="arm").plot.waterfall(
        data, "change", **more
    )


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_bars_are_the_values_from_high_to_low(engine):
    data, subjects, color = BEST, SUBJECTS, COLOR
    if engine == "polars":
        data, subjects = pl.from_pandas(BEST), pl.from_pandas(SUBJECTS)
        color = {**COLOR, "data": pl.from_pandas(RESPONSE)}
    plot = draw(data, subjects, color=color)
    want = (
        BEST.dropna()
        .merge(RESPONSE, on="id")
        .sort_values("change", ascending=False, kind="stable")
    )
    found = bars(plot.axes)
    np.testing.assert_allclose([h for h, _ in found], want["change"])
    assert [c for _, c in found] == [RESPONSES[r] for r in want["resp"]]
    numbers = plot.numbers
    assert sorted(numbers["subject"]) == sorted(want["id"])
    check_readable(plot)


def test_color_is_the_recorded_response_not_the_height():
    one = pd.DataFrame({"id": ["a", "b"], "change": [-60.0, -20.0], "r": ["PD", "PR"]})
    plot = ts.plot.waterfall(one, "change", id="id", color="r")
    assert [c for _, c in bars(plot.axes)] == [RESPONSES["PR"], RESPONSES["PD"]]


def legend(plot):
    return [w for w in words(plot.pages[0]) if re.search(r" \(\d+\)$", w)]


def test_responses_that_occur_are_in_the_legend_in_their_order():
    shown = BEST.dropna().merge(RESPONSE, on="id")["resp"].value_counts()
    assert not {"CR", "NE"} & set(shown.index)
    want = [f"{r} ({shown[r]})" for r in RESPONSES if r in shown]
    assert legend(draw()) == want


def test_levels_of_the_user_are_all_in_the_legend():
    plot = draw(levels={"resp": [*RESPONSES]})
    assert [t.split(" (")[0] for t in legend(plot)] == [*RESPONSES]
    assert "NE (0)" in legend(plot)


def test_a_level_of_subjects_without_a_bar_is_not_in_the_legend():
    one = pd.DataFrame(
        {"id": ["a", "b", "c"], "change": [-6.0, 2.0, np.nan], "r": ["PR", "SD", "CR"]}
    )
    plot = ts.plot.waterfall(one, "change", id="id", color="r")
    assert legend(plot) == ["PR (1)", "SD (1)"]
    small = ts.plot.waterfall(one.assign(r=list("xyz")), "change", id="id", color="r")
    assert legend(small) == ["x (1)", "y (1)"]


def test_not_evaluable_does_not_look_like_not_recorded():
    one = pd.DataFrame({"id": ["a", "b"], "change": [6.0, 2.0], "r": ["NE", None]})
    look = key_colors(ts.plot.waterfall(one, "change", id="id", color="r"))
    known, unknown = (brightness(look[k]) for k in ("NE (1)", "Not recorded (1)"))
    assert (unknown + 0.05) / (known + 0.05) > 1.5


def test_note_counts_who_is_missing():
    assert draw().notes == (
        "4 of 30 subjects are not shown: 3 with no row in the data, 1 with no value.",
    )


def test_lines_are_drawn_only_if_written():
    def across(plot):
        ends = [line.get_ydata() for line in plot.axes.lines]
        return sorted({float(y[0]) for y in ends if len(set(y)) == 1 and len(y) == 2})

    assert across(draw()) == [0.0]
    plot = draw(y_lines={20: "+20%", -30: "-30%"})
    assert across(plot) == [-30.0, 0.0, 20.0]
    assert {"+20%", "\N{MINUS SIGN}30%"} <= set(words(plot.pages[0]))


def test_a_cut_bar_prints_its_real_value():
    plot = draw(y_axis={"max": 100})
    assert bars(plot.axes)[0][0] == 100
    assert "138" in words(plot.pages[0])
    first = plot.numbers.iloc[0]
    assert (first["value"], first["drawn"]) == (138.4, 100)
    check_readable(plot)


def test_pair_stands_side_by_side():
    two = pd.concat(
        [BEST.assign(kind="Injected"), BEST.assign(kind="Other", change=-5.0)]
    )
    plot = draw(two, pair="kind")
    rows = plot.numbers[plot.numbers["part"] == "bar"]
    assert len(rows) == 26 + 27
    middle = rows.groupby("subject")["x"].mean().sort_values()
    assert np.allclose(np.diff(middle[:-1]).round(6) % 1, 0)
    edges = sorted((p.get_x(), p.get_x() + p.get_width()) for p in plot.axes.patches)
    assert len(edges) == 53
    for (_, end), (start, _) in pairwise(edges):
        assert start > end - 1e-9
    assert {"Injected", "Other"} <= set(words(plot.pages[0]))
    with pytest.raises(InputError, match="pair="):
        draw(two)


def key_colors(plot):
    """The color of each sample in the legend, by its text."""
    drawn(plot.pages[0])
    sections = plot.pages[0].sections
    return {e.label: e.look["facecolor"] for s in sections for e in s.entries}


def test_samples_of_a_pair_have_the_color_of_the_bars():
    two = pd.concat([BEST.assign(kind="Injected"), BEST.assign(kind="Other")])
    plot = ts.plot.waterfall(two, "change", id="id", pair="kind")
    assert set(key_colors(plot).values()) == {c for _, c in bars(plot.axes)}


def test_bars_are_equally_wide_on_every_page():
    plot = draw(per_page=10)
    assert len(plot.pages) == 3
    wide = {
        round(p.get_window_extent().width, 3)
        for page in plot.pages
        for p in page.axes[0].patches
    }
    limits = {page.axes[0].get_ylim() for page in plot.pages}
    assert len(wide) == len(limits) == 1
    assert sum(len(page.axes[0].patches) for page in plot.pages) == 26


def test_marks_stand_beyond_the_bar():
    plot = draw(marks={"Confirmed": {"where": {"confirmed": "Y"}, "symbol": "star"}})
    shown = SUBJECTS[SUBJECTS["id"].isin(BEST.dropna()["id"])]
    want = set(shown.loc[shown["confirmed"] == "Y", "id"])
    rows = plot.numbers
    assert set(rows.loc[rows["mark"] == "Confirmed", "subject"]) == want
    assert f"Confirmed ({len(want)})" in words(plot.pages[0])
    stars = [line for line in plot.axes.lines if line.get_marker() == "*"]
    assert len(stars) == len(want)
    box = {round(p.get_x() + p.get_width() / 2, 3): p for p in plot.axes.patches}
    for star in stars:
        ((x, _),) = star.get_transform().transform(star.get_xydata())
        at = plot.axes.transData.inverted().transform((x, 0))[0]
        bar = box[min(box, key=lambda k: abs(k - at))]
        assert (
            not star.get_window_extent()
            .shrunk(0.5, 0.5)
            .overlaps(bar.get_window_extent())
        )


def test_two_marks_of_one_bar_stand_above_each_other():
    plot = draw(marks={"One": {"symbol": "star"}, "Two": {"symbol": "circle"}})
    drawn(plot.pages[0])
    kinds = {m: [x for x in plot.axes.lines if x.get_marker() == m] for m in "*o"}
    assert len(kinds["*"]) == len(kinds["o"]) == 26
    for a, b in zip(kinds["*"], kinds["o"], strict=True):
        one, two = a.get_window_extent(), b.get_window_extent()
        assert one.x0 + one.x1 == pytest.approx(two.x0 + two.x1, abs=2)
        assert not one.shrunk(0.6, 0.6).overlaps(two.shrunk(0.6, 0.6))


def test_panels_hold_their_own_subjects():
    plot = draw(panels="arm")
    shown = SUBJECTS[SUBJECTS["id"].isin(BEST.dropna()["id"])]["arm"].value_counts()
    assert [len(ax.patches) for ax in plot.axes] == [shown["Drug A"], shown["Drug B"]]
    check_readable(plot)


@pytest.mark.parametrize("n", [0, 1, 2])
def test_few_subjects(n):
    plot = ts.plot.waterfall(BEST.head(n), "change", id="id", y_lines=[20])
    check_readable(plot)
    assert len(plot.axes.patches) == n
    assert all(p.get_width() < 1 for p in plot.axes.patches)


def test_column_before_the_table_is_an_error():
    with pytest.raises(InputError, match="table first, then the column 'change'"):
        ts.plot.waterfall("change", BEST, id="id")


def test_only_missing_values():
    plot = ts.plot.waterfall(BEST.assign(change=np.nan), "change", id="id")
    assert plot.notes == ("27 of 27 subjects are not shown: 27 with no value.",)
    check_readable(plot)


def test_two_rows_of_one_subject_are_an_error():
    with pytest.raises(InputError, match="Subject P02 has more than one change"):
        draw(pd.concat([BEST, BEST.iloc[[1]]]))
    with pytest.raises(InputError, match="two values of resp"):
        both = pd.concat([RESPONSE, RESPONSE.head(1).assign(resp="NE")])
        draw(color={"data": both, "value": "resp"})


def test_colors_need_something_that_they_show():
    with pytest.raises(InputError, match=r"colors=: .* by= or color="):
        ts.plot.waterfall(BEST, "change", id="id", colors={"Placebo": "red"})
