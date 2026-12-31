"""Spider plot: every line is read back and compared with the rows of the data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from patients import best, people, response, scans
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot._colors import RESPONSES
from tabsummary._old_plot.spider import QUIET

SUBJECTS = people()
BEST = best(SUBJECTS)
RESPONSE = response(BEST)
SCANS = scans(BEST)
COLOR = {"data": RESPONSE, "value": "resp"}


def draw(data=SCANS, **more):
    return ts.subject_data(SUBJECTS, id="id").plot.spider(data, "change", "day", **more)


def lines(ax):
    """All lines of subjects, without those of the axes."""
    return [
        [tuple(p) for p in line.get_xydata()]
        for line in ax.lines
        if (line.get_gid() or "").startswith("tip")
    ]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_lines_are_the_rows_of_the_data(engine):
    data = SCANS.sample(frac=1, random_state=1)  # the order of the rows is free
    data = data if engine == "pandas" else pl.from_pandas(data)
    plot = draw(data)
    want = [
        [(0.0, 0.0), *zip(own["day"].astype(float), own["change"], strict=True)]
        for _, own in SCANS.sort_values("day").groupby("id")
    ]
    assert sorted(lines(plot.axes)) == sorted(want)
    assert len(plot.numbers) == len(SCANS) + SCANS["id"].nunique()
    assert "All lines start at time 0 with a change of 0." in plot.notes
    check_readable(plot)


def test_from_zero_can_be_left_out():
    plot = draw(from_zero=False)
    assert sum(map(len, lines(plot.axes))) == len(SCANS)
    assert not any("time 0" in n for n in plot.notes)


def test_time_is_shown_in_another_unit():
    plot = draw(time_unit="days", show_in="weeks")
    ends = sorted(line[-1][0] for line in lines(plot.axes))
    np.testing.assert_allclose(ends, sorted(SCANS.groupby("id")["day"].max() / 7))
    assert "Time (weeks)" in words(plot.pages[0])


def test_color_is_the_recorded_response():
    plot = draw(color=COLOR)
    rows = plot.numbers.drop_duplicates("subject").set_index("subject")["color"]
    want = RESPONSE.set_index("id")["resp"].loc[rows.index]
    assert (rows == want).all()
    drawn = {line.get_color() for line in plot.axes.lines if line.get_gid()}
    assert drawn <= {*RESPONSES.values(), "#8A8F98", "#4A4F57"}


def test_only_what_occurs_is_in_the_legend_and_unknown_looks_different():
    data = pd.DataFrame(
        {"id": ["a", "a", "b", "b"], "day": [1, 9, 1, 9], "change": [1.0, 2, 3, 4]}
    ).assign(r=["NE", "NE", None, None])
    plot = ts.plot.spider(data, "change", "day", id="id", color="r")
    words(plot.pages[0])
    (section,) = plot.pages[0].sections
    looks = {e.label: e.look for e in section.entries}
    assert [*looks] == ["NE (1)", "Not recorded (1)"]
    assert len({look["color"] for look in looks.values()}) == 2
    drawn = {line.get_color() for line in plot.axes.lines if line.get_gid()}
    assert drawn == {look["color"] for look in looks.values()}
    data["r"] = "PR"
    every = ts.plot.spider(
        data, "change", "day", id="id", color="r", levels={"r": ["CR", "PR"]}
    )
    assert "CR (0)" in words(every.pages[0])


def test_panels_split_the_lines():
    plot = draw(SCANS.merge(RESPONSE, on="id"), panels="resp", color="resp")
    counts = SCANS.merge(RESPONSE, on="id").groupby("resp")["id"].nunique()
    titles = [ax.get_title(loc="left") for ax in plot.axes]
    assert titles == [r for r in RESPONSES if r in counts]
    assert [len(lines(ax)) for ax in plot.axes] == [counts.get(r, 0) for r in titles]
    assert len({ax.get_ylim() for ax in plot.axes}) == 1
    check_readable(plot)


def test_highlight_names_a_few_and_greys_the_rest():
    plot = draw(highlight=["P02", "P05"])
    strong = [t for t in words(plot.pages[0]) if t in set(SUBJECTS["id"])]
    assert sorted(strong) == ["P02", "P05"]
    colors = [line.get_color() for line in plot.axes.lines if line.get_gid()]
    assert colors.count(QUIET) == len(colors) - 2 == SCANS["id"].nunique() - 2
    check_readable(plot)
    with pytest.raises(InputError, match="'P99' is not in this figure"):
        draw(highlight="P99")


def test_strong_lines_without_groups_have_their_own_colors():
    plot = ts.plot.spider(
        SCANS, "change", "day", id="id", highlight=["P02", "P05", "P07"]
    )
    strong = [
        (line.get_color(), line.get_marker())
        for line in plot.axes.lines
        if line.get_gid() and line.get_color() != QUIET
    ]
    assert len({c for c, _ in strong}) == len({m for _, m in strong}) == 3


def test_symbols_at_the_edge_are_whole():
    plot = draw()
    plot._repr_png_()
    page = plot.pages[0]
    last = max(
        (line for line in plot.axes.lines if line.get_gid()),
        key=lambda line: line.get_xdata()[-1],
    )
    x = plot.axes.transData.transform(last.get_xydata()[-1])[0]
    assert not last.get_clip_on()
    assert x + last.get_markersize() / 2 * page.dpi / 72 < page.bbox.x1


def test_a_shorter_axis_cuts_and_counts():
    plot = draw(x_axis={"max": 100})
    late = int((SCANS["day"] > 100).sum())
    assert f"Not shown: {late} values outside the axis range." in plot.notes


def test_followed_until_here():
    plot = draw(numbers_below="n", x_axis={"ticks": "every 100"})
    last = SCANS.groupby("id")["day"].max()
    want = [str(int((last >= t).sum())) for t in range(0, last.max() + 1, 100)]
    found = words(plot.pages[0])
    at = found.index("Subjects")
    assert found[at + 1 : at + 1 + len(want)] == want


def test_marks_without_a_day_stand_at_the_end():
    plot = draw(marks={"Stopped": {"where": {"why": "Side effect"}}})
    rows = plot.numbers
    own = rows[rows["mark"] == "Stopped"].set_index("subject")["time"]
    last = SCANS.groupby("id")["day"].max()
    want = SUBJECTS.loc[SUBJECTS["why"] == "Side effect", "id"]
    want = [i for i in want if i in last.index]
    assert dict(own) == {i: float(last[i]) for i in want}


def test_a_mark_between_two_visits_lies_on_the_line():
    scans = pd.DataFrame({"id": ["A"] * 2, "day": [10, 30], "change": [-20.0, 40.0]})
    lost = pd.DataFrame({"id": ["A"], "day": [15]})
    plot = ts.plot.spider(
        scans, "change", "day", id="id",
        marks={"Pause": {"data": lost, "day": "day", "symbol": "square"}},
    )  # fmt: skip
    (mark,) = [x for x in plot.axes.lines if x.get_marker() == "s"]
    assert mark.get_xydata().tolist() == [[15.0, -5.0]]


@pytest.mark.parametrize("n", [0, 1])
def test_few_rows(n):
    plot = ts.plot.spider(SCANS.head(n), "change", "day", id="id")
    check_readable(plot)
    assert len(lines(plot.axes)) == n


def test_missing_values_are_counted():
    data = pd.concat(
        [SCANS, pd.DataFrame({"id": ["P01"], "day": [np.nan], "change": [5.0]})]
    )
    assert "Not shown: 1 value with missing time." in draw(data).notes
    with pytest.raises(InputError, match="two values of change"):
        draw(pd.concat([SCANS, SCANS.head(1)]))


def test_a_log_axis_starts_at_the_smallest_value():
    data = pd.DataFrame(
        {"id": ["a", "a", "b", "b"], "day": [10, 100, 20, 90], "size": [4, 30, 9, 60]}
    )
    more = {"id": "id", "from_zero": False}
    ax = ts.plot.spider(data, "size", "day", y_axis="log", x_axis="log", **more).axes
    assert 0 < ax.get_ylim()[0] <= 4 and ax.get_ylim()[1] >= 60
    assert 0 < ax.get_xlim()[0] <= 10 and ax.get_xlim()[1] >= 100


@pytest.mark.parametrize("word", ["total", "pool"])
def test_a_subject_has_one_line_so_there_are_no_added_groups(word):
    with pytest.raises(InputError, match=f"{word}= has no meaning in this figure"):
        ts.plot.spider(SCANS, "change", "day", id="id", **{word: True})
