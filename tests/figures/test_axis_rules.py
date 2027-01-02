"""Dates and minor ticks: they stand to scale, and the ticks are starts of a calendar.

What no test here sees: that the ticks look good. Look at a figure for that.
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults
from looking import texts as texts_of

import tabsummary as ts
from tabsummary._errors import InputError
from tabsummary.plot import _dates

DAYS = ["2024-01-05", "2024-02-10", "2024-03-01", "2024-05-20", "2024-08-30",
        "2025-01-15"]  # fmt: skip
DATA = pd.DataFrame(
    {
        "id": range(6),
        "date": pd.to_datetime(DAYS),
        "value": [1.0, 3, 2, 5, 4, 6],
        "day": range(1, 7),
    }
)
RNG = np.random.default_rng(5)
SPOTS = pd.DataFrame({"x": RNG.uniform(0, 20, 60), "y": np.exp(RNG.normal(3, 1.2, 60))})


def ecdf(data=DATA, x="date", **words):
    return ts.plot.ecdf(data, x, **words)


def spots(data=SPOTS, x="x", y="y"):
    return ts.plot.scatter(data, x, y)


def area(plot):
    page = plot._layout_of()
    assert faults(page) == []
    return page.plots[0]


def days(plot):
    return [_dates.text_of(v) for v in area(plot).x.places]


def labels(plot):
    return texts_of(plot._layout_of(), "tick_labels")


# ---- the ticks of a calendar


def test_the_year_stands_below_the_first_month_and_where_it_changes():
    plot = ecdf().x_axis(ticks="every 3 months", limits=("2024-01-01", None))
    assert days(plot)[0] == "2024-01-01" and len(days(plot)) == 5
    shown = [t for t in labels(plot) if not t.isdigit() or len(t) == 4]
    assert sorted(shown) == sorted(["Jan", "Apr", "Jul", "Oct", "Jan", "2024", "2025"])


@pytest.mark.parametrize(
    ("said", "want"),
    [
        ("every month", ["2024-02-01", "2024-03-01", "2024-04-01"]),
        ("every 2 months", ["2024-03-01"]),
        ("every 2 weeks", ["2024-01-22", "2024-02-05", "2024-02-19", "2024-03-04",
                           "2024-03-18", "2024-04-01"]),
        ("every 30 days", ["2024-01-17", "2024-02-16", "2024-03-17"]),
        (["2024-02-29", dt.date(2024, 4, 9)], ["2024-02-29", "2024-04-09"]),
        ({"Start": np.datetime64("2024-01-20")}, ["2024-01-20"]),
    ],
)  # fmt: skip
def test_the_reader_chooses_the_ticks(said, want):
    plot = ecdf(where={"day": "<4"})
    plot = plot.x_axis(ticks=said, limits=("2024-01-17", dt.date(2024, 4, 10)))
    assert days(plot) == want
    scale = area(plot).x.scale
    ends = _dates.text_of(scale.low), _dates.text_of(scale.high)
    assert ends == ("2024-01-17", "2024-04-10")


def test_the_format_of_the_reader():
    plot = ecdf().x_axis(
        ticks="every year", format="%d %b %Y", limits=("2024-01-01", None)
    )
    assert {"01 Jan 2024", "01 Jan 2025"} <= {*labels(plot)}


@pytest.mark.parametrize("width", [2.6, 3.4, 5.0, 9.0])
@pytest.mark.parametrize("said", [None, "every month", "every 2 weeks"])
@pytest.mark.parametrize("form", [None, "%d %b %Y"])
def test_dates_never_lie_on_each_other(width, said, form):
    """29 dates have no room on a narrow axis, turned or not: that is told."""
    plot = ecdf().layout(width=width).x_axis(ticks=said, format=form)
    if said == "every 2 weeks" and width < 4:
        with pytest.raises(InputError, match="29 names have no room"):
            plot._layout_of()
    else:
        assert days(plot) and labels(plot)  # `area` looks for texts on each other


def test_a_narrow_axis_keeps_january():
    plot = ecdf().layout(width=3.2)
    plot = plot.x_axis(ticks="every month", limits=("2023-11-01", "2025-02-01"))
    assert len(days(plot)) == 16
    found = labels(plot)
    assert {"Nov 2023", "Dec", "Jan 2024", "Feb", "Jan 2025"} <= {*found}


def test_the_words_of_the_user_for_a_tick_stay():
    plot = ecdf().x_axis(ticks="every 3 months").replace_text({"Jul": "July"})
    assert "July" in labels(plot)


def test_times_of_a_day():
    when = pd.to_datetime(["2024-01-01 08:00", "2024-01-01 12:30", "2024-01-02 06:00"])
    data = pd.DataFrame({"when": when.tz_localize("Asia/Kolkata"), "y": [1, 2, 3]})
    plot = spots(data, "when")
    assert {"00:00", "1 Jan 2024", "2 Jan 2024"} <= {*labels(plot)}
    assert list(plot.numbers["x"]) == list(when)


@pytest.mark.parametrize("found", [["2024-01-05"], ["2024-01-05", "2024-01-06"]])
def test_whole_days_have_no_hours(found):
    data = pd.DataFrame({"when": pd.to_datetime(found)})
    assert not [t for t in labels(ecdf(data, "when")) if ":" in t]


@pytest.mark.parametrize("kind", ["pandas", "objects", "polars"])
def test_all_kinds_of_dates_stand_at_the_same_place(kind):
    data = DATA[["id", "date", "value"]]
    if kind == "objects":
        data = data.assign(date=[d.date() for d in data["date"]])
    if kind == "polars":
        data = pl.from_pandas(data).with_columns(pl.col("date").cast(pl.Date))
    plot = spots(data, "date", "value")
    at = {float(v) for m in area(plot).marks if m.part == "points" for v in m.x}
    assert np.diff(sorted(at)).tolist() == [36, 20, 80, 102, 138]
    found = [pd.Timestamp(v) for v in plot.numbers["x"].to_list()]
    assert found == list(DATA["date"])
    if kind == "polars":
        assert plot.numbers["x"].dtype == pl.Date


def test_a_time_difference_is_a_number_of_days():
    data = DATA.assign(length=DATA["date"] - DATA["date"][0])
    want = [0, 36, 56, 136, 238, 376]
    for one in (data, pl.from_pandas(data)):
        assert spots(one, "length", "value").numbers["x"].to_list() == want
    half = pd.DataFrame({"d": pd.to_timedelta(["36h", "12h", None]), "y": [1, 2, 3]})
    assert spots(half, "d").numbers["x"].tolist() == [1.5, 0.5]


# ---- the ticks between the ticks


@pytest.mark.parametrize(
    ("ticks", "between", "places"),
    [
        ("every 10", True, [2, 4, 6, 8, 12, 14, 16, 18]),
        ("every 10", "every 5", [5, 15]),
        ("every 10", 1, [5, 15]),
        ("every 4", True, [v for v in range(1, 20) if v % 4]),
        ("every 10", [3, 10, 14], [3, 14]),
    ],
)
def test_minor_ticks(ticks, between, places):
    plot = spots().x_axis(limits=(0, 20), ticks=ticks, minor_ticks=between)
    found = area(plot)
    assert [round(v, 6) for v in found.x.small] == places
    assert not [*found.y.small]


def test_minor_ticks_of_a_log_axis_are_2_to_9():
    side = area(spots().y_axis(scale="log", limits=(1, 100), minor_ticks=True)).y
    every = {m * t for t in (1, 10) for m in range(1, 10)} | {100}
    assert {round(v, 6) for v in side.small} == every - {*side.places}


def test_a_short_log_axis_is_divided_like_a_linear_one():
    data = SPOTS.assign(y=RNG.uniform(0.7, 1.6, len(SPOTS)))
    plot = spots(data).y_axis(scale="log", limits=(0.6, 1.8), minor_ticks=True)
    side = area(plot).y
    assert {0.7, 0.9, 1.1} <= {round(v, 6) for v in [*side.small, *side.places]}


@pytest.mark.parametrize(
    ("ticks", "first"),
    [
        ("every year", ["2024-04-01", "2024-07-01", "2024-10-01"]),
        ("every 3 months", ["2024-02-01", "2024-03-01", "2024-05-01", "2024-06-01"]),
    ],
)
def test_minor_ticks_of_dates_follow_the_calendar(ticks, first):
    plot = ecdf().x_axis(ticks=ticks, limits=("2024-01-01", None), minor_ticks=True)
    found = [_dates.text_of(v) for v in area(plot).x.small]
    assert found[: len(first)] == first


# ---- the line nearest to an axis


@pytest.mark.parametrize("which", ["x", "y"])
@pytest.mark.parametrize("scale", ["linear", "log"])
def test_a_line_never_lies_on_the_axis(which, scale):
    """The lowest line has its own height above the axis, so that it can be seen."""
    table = pd.DataFrame({"x": [20.0, 30, 70], "y": [20.0, 40, 90]})
    plot = spots(table).add_refline(**{which: 10}, label="Limit")
    plot = getattr(plot, f"{which}_axis")(scale=scale)
    side = getattr(area(plot), which).scale
    assert 0.03 < side(10) <= 0.1
    # What the user wrote wins.
    plot = getattr(plot, f"{which}_axis")(limits=(10, None))
    assert getattr(area(plot), which).scale.low == 10


# ---- what stops, with help


def about_x(**words):
    return lambda plot: plot.x_axis(**words)


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (about_x(ticks="every 3"), 'not a date. Write "every month"'),
        (about_x(ticks="0 to 24 by 3"), 'not a date. Write "every month"'),
        (about_x(ticks=[1, 2]), 'dates. Write "every month"'),
        (about_x(limits=(3, None)), "dates"),
        (about_x(scale="log"), "dates have no log scale"),
        (about_x(format="percent"), "for numbers"),
        (about_x(format="date"), "how a date is written"),
        (about_x(limits=("2024-02-30", None)), "2024-02-30"),
        (about_x(limits=("2025-01-01", "2024-01-01")), "2025-01-01"),
        (about_x(limits=("2024-01-01", 9)), "dates"),
        (about_x(ticks="every day"), "larger step"),
        (about_x(minor_ticks="every 1"), "not a date"),
        (lambda p: p.add_refline(x=5), "dates"),
        (lambda p: p.x2_axis(multiply=2, label="a"), "dates"),
    ],
)
def test_wrong_words_for_dates(change, says):
    with pytest.raises(InputError, match=says):
        change(ecdf())._layout_of()


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (about_x(ticks="every month"), 'Write "every 3"'),
        (about_x(ticks=["2024-01-01"]), 'Write "every 3"'),
        (about_x(limits=("2024-01-01", None)), "number"),
        (about_x(format="%d"), "dates"),
        (about_x(minor_ticks="every month"), 'Write "every 3"'),
        (about_x(minor_ticks={"a": 1}), "no labels"),
        (about_x(ticks=[1, 2, 5], minor_ticks=True), 'minor_ticks="every 1"'),
        (lambda p: p.add_refline(x="2024-06-01"), "2024-06-01"),
    ],
)
def test_words_for_dates_on_an_axis_of_numbers(change, says):
    with pytest.raises(InputError, match=says):
        change(ecdf(x="day"))._layout_of()


# ---- texts and lines around the plot


def test_own_texts_change_the_second_axis_too():
    plot = spots().y2_axis(label="Glucose").replace_text({"Glucose": "Glukose"})
    assert "Glukose" in texts_of(plot._layout_of(), "axis_labels")


def test_the_minor_grid_brings_its_places():
    assert area(spots().y_axis(scale="log").minor_grid(axis="y")).y.small
    assert not area(spots()).y.small


def test_a_data_set_with_an_empty_label_shows_the_name_of_the_column():
    empty = SPOTS.copy()
    empty.attrs["labels"] = {"x": ""}  # as SAS writes it
    assert "x" in texts_of(spots(empty)._layout_of(), "axis_labels")


def test_texts_of_near_lines_do_not_cover_each_other():
    plot = spots(SPOTS.assign(x=SPOTS["x"] - 10))
    for at, text in {0: "No change", 1: "One better", -1: "One worse"}.items():
        plot = plot.add_refline(x=at, label=text)
    assert faults(plot._layout_of()) == []
    assert len(texts_of(plot._layout_of(), "reflines")) == 3


def test_a_file_with_everything(tmp_path):
    data = SPOTS.assign(sex=["F", "M"] * 30)
    plot = ts.plot.scatter(data, "x", "y", by="sex").borders().minor_grid()
    plot = plot.x_axis(minor_ticks=True).y_axis(scale="log").legend("right")
    plot = plot.x2_axis().y2_axis()
    assert faults(plot._layout_of()) == []
    for kind in ("pdf", "png", "svg", "html"):
        plot.save(tmp_path / f"a.{kind}")
        assert (tmp_path / f"a.{kind}").stat().st_size > 1000


def test_two_equal_reference_lines_are_one():
    """The last look counts. Another label, another panel or another axis is no twin."""
    data = pd.DataFrame({"x": [1.0, 2, 3, 1, 2, 3], "y": [1.0, 2, 4, 2, 3, 5],
                         "kind": [*"aaabbb"]})  # fmt: skip
    plot = ts.plot.scatter(data, "x", "y").add_refline(y=2).add_refline(y=[2.0, 3])

    def lines(plot):
        page = plot._layout_of()
        return [s for s in page.strokes if s.part == "reflines"]

    assert len(lines(plot)) == 2
    red = lines(plot.add_refline(y=2, color="red"))
    assert sorted(s.look["color"] == "red" for s in red) == [False, True]
    assert len(lines(plot.add_refline(x=2))) == 3
    assert len(plot.add_refline(y=2, label="Limit")._spec.refs) == 3
    shaded = plot.add_shading(y=(2, 3)).add_shading(y=(2, 3))
    assert sum(b.part == "shading" for b in shaded._layout_of().boxes) == 1
    two = ts.plot.scatter(data, "x", "y", panels="kind").add_refline(y=2, panel="a")
    assert len(lines(two.add_refline(y=2, panel="b").add_refline(y=2, panel="a"))) == 2
