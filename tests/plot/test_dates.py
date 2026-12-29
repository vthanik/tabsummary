"""Dates on an axis: they stand true to scale, and the marks are starts of a calendar.

What no test here sees: that the marks look good. Look at a figure for that.
"""

from __future__ import annotations

import datetime as dt
import itertools
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reading import drawn

import tabular_summary as ts
from tabular_summary._errors import InputError
from tabular_summary.plot import _dates

DAYS = ["2024-01-05", "2024-02-10", "2024-03-01", "2024-05-20", "2024-08-30",
        "2025-01-15"]  # fmt: skip
ENDS = ["2024-02-05", "2024-03-10", "2024-03-01", "2024-07-02", "2024-09-30",
        "2025-02-15"]  # fmt: skip
DATA = pd.DataFrame(
    {
        "id": range(6),
        "arm": list("ababab"),
        "date": pd.to_datetime(DAYS),
        "end": pd.to_datetime(ENDS),
        "text": DAYS,
        "value": [1.0, 3, 2, 5, 4, 6],
        "day": range(1, 7),
    }
)
DATA["length"] = DATA["end"] - DATA["date"]
BARS = {"start": "date", "end": "end"}
VISITS = pd.DataFrame(
    [
        {"id": i, "date": date, "value": i + 0.5 * k}
        for i in range(8)
        for k, date in enumerate(pd.to_datetime(DAYS))
    ]
)


def scatter(data: Any = DATA, x: str = "date", y: str = "value", **words: Any) -> Any:
    return ts.plot.scatter(data, x, y, **words)


FIGURES: dict[str, Any] = {
    "scatter": scatter,
    "ecdf": lambda **w: ts.plot.ecdf(DATA, "date", **w),
    "histogram": lambda **w: ts.plot.histogram(DATA, "date", **w),
    "lines": lambda **w: ts.plot.lines(VISITS, "value", time="date", id="id", **w),
    "means": lambda **w: ts.plot.means(VISITS, "value", time="date", id="id", **w),
    "boxplot": lambda **w: ts.plot.boxplot(VISITS, "value", time="date", id="id", **w),
    "swimmer": lambda **w: ts.plot.swimmer(DATA, BARS, id="id", **w),
    "timeline": lambda **w: ts.plot.timeline(DATA, 3, id="id", bars=BARS, **w),
}


def labels(plot: Any, which: str = "x") -> list[str]:
    """The texts of the marks as they print."""
    drawn(plot.pages[0])
    ax = plot.pages[0].axes[-1]
    return [t.get_text() for t in getattr(ax, f"get_{which}ticklabels")()]


def ticks(plot: Any) -> list[str]:
    return [_dates.text_of(v) for v in plot.pages[0].axes[-1].get_xticks()]


# ---- the marks


@pytest.mark.parametrize("name", FIGURES)
def test_a_column_of_dates_makes_a_calendar_axis(name: str) -> None:
    plot = FIGURES[name]()
    dates = [dt.date.fromisoformat(t) for t in ticks(plot)]
    assert len(dates) > 1
    first = {d.day == 1 for d in dates}, {d.weekday() == 0 for d in dates}
    assert {True} in first, "starts of months, or Mondays"
    texts = [t for t in labels(plot) if t]
    assert texts[0].endswith("\n2024")
    years = [t.partition("\n")[2] for t in texts if "\n" in t]
    assert len(years) == len(set(years)), "a year stands only where it changes"


def test_the_year_stands_below_the_first_month_and_where_it_changes() -> None:
    assert labels(scatter(x_axis={"min": "2024-01-01", "ticks": "every 3 months"})) == [
        "Jan\n2024", "Apr", "Jul", "Oct", "Jan\n2025",
    ]  # fmt: skip
    turned = labels(scatter(x_axis={"reverse": True, "ticks": "every 3 months"}))
    assert turned == ["Jan", "Apr", "Jul", "Oct\n2024", "Jan\n2025"]


@pytest.mark.parametrize(
    "said, want",
    [
        ("every month", ["2024-02-01", "2024-03-01", "2024-04-01"]),
        ("every 2 months", ["2024-03-01"]),
        ("every 2 weeks", ["2024-01-22", "2024-02-05", "2024-02-19", "2024-03-04",
                           "2024-03-18", "2024-04-01"]),
        ("every 30 days", ["2024-01-17", "2024-02-16", "2024-03-17"]),
        (["2024-02-29", dt.date(2024, 4, 9)], ["2024-02-29", "2024-04-09"]),
        ({"Start": np.datetime64("2024-01-20")}, ["2024-01-20"]),
        ({"2024-01-20": "Start"}, ["2024-01-20"]),
    ],
)  # fmt: skip
def test_the_reader_chooses_the_marks(said: Any, want: list[str]) -> None:
    ends = {"min": "2024-01-17", "max": dt.date(2024, 4, 10)}
    plot = scatter(where={"day": "<4"}, x_axis={"ticks": said, **ends})
    assert ticks(plot) == want
    low, high = plot.axes.get_xlim()
    assert (_dates.text_of(low), _dates.text_of(high)) == ("2024-01-17", "2024-04-10")


def test_starts_of_years_and_of_months_that_do_not_fill_a_year() -> None:
    a, b = (_dates.number_of(dt.date(y, 2, 1)) for y in (2019, 2031))
    years = [_dates.text_of(v)[:4] for v in _dates.starts((5, "year"), a, b)]
    assert years == ["2020", "2025", "2030"]
    five = _dates.starts((5, "month"), a, a + 400)
    assert [_dates.text_of(v)[:7] for v in five] == ["2019-02", "2019-07", "2019-12"]


def test_the_format_of_the_reader() -> None:
    texts = labels(scatter(x_axis={"ticks": "every year", "format": "%d %b %Y"}))
    assert texts == ["01 Jan 2024", "01 Jan 2025"]


@pytest.mark.parametrize("width", [2.6, 3.4, 5.0, 9.0])
@pytest.mark.parametrize("said", [None, "every month", "every 2 weeks"])
@pytest.mark.parametrize("form", [None, "%d %b %Y"])
def test_dates_never_lie_on_each_other(width: float, said: Any, form: Any) -> None:
    words = {k: v for k, v in (("ticks", said), ("format", form)) if v}
    for name in ("scatter", "swimmer"):
        plot = FIGURES[name](size=(width, 3.0), x_axis=words)
        renderer = drawn(plot.pages[0])
        texts = [t for t in plot.axes.get_xticklabels() if t.get_text()]
        assert texts
        boxes = [t.get_window_extent(renderer) for t in texts]
        for a, b in itertools.pairwise(boxes):
            assert a.x1 < b.x0


def test_a_narrow_axis_keeps_january() -> None:
    month = {"ticks": "every month", "min": "2023-11-01", "max": "2025-02-01"}
    texts = labels(scatter(size=(3.2, 3.0), x_axis=month))
    assert len(texts) == 16
    assert "Jan\n2024" in texts and "Jan\n2025" in texts and "" in texts


@pytest.mark.parametrize(
    "room, want",
    [
        (12, ["Nov", "Dec", "Jan", "Feb"]),
        (22, ["Nov", "Jan", "Mar", "May"]),
        (32, ["Jan", "Apr", "Jul", "Oct"]),
        (42, ["Jan", "May", "Sep", "Jan"]),
        (52, ["Jan", "Jul", "Jan", "Jul"]),
        (62, ["Jan", "Jul", "Jan", "Jul"]),
        (72, ["Jan", "Jan"]),
    ],
)
def test_labels_without_room_leave_whole_parts_of_a_year(
    room: float, want: list[str]
) -> None:
    low, high = (_dates.number_of(dt.date(y, 11, 1)) for y in (2023, 2025))
    months = _dates.starts((1, "month"), low, high)
    at = [10.0 * i for i in range(len(months))]
    texts = _dates.fitting(months, None, at, lambda text: room - 5)
    assert [t[:3] for t in texts if t][: len(want)] == want


def test_every_minute_comes_back_as_it_was() -> None:
    start = dt.datetime(2024, 2, 29)
    for i in range(1440):
        date = start + dt.timedelta(minutes=i)
        assert _dates.date_of(_dates.number_of(date)) == date


def test_a_column_of_dates_without_any_value_stays_one() -> None:
    for data in (DATA, pl.from_pandas(DATA)):
        numbers = ts.plot.timeline(data, 3, id="id", bars={"start": "date"}).numbers
        assert numbers["end"].dtype == numbers["start"].dtype


def test_the_words_of_the_user_for_a_mark_stay() -> None:
    texts = {"Jul": "July"}
    assert "July" in labels(scatter(x_axis={"ticks": "every 3 months"}, texts=texts))


def test_times_of_a_day() -> None:
    when = pd.to_datetime(["2024-01-01 08:00", "2024-01-01 12:30", "2024-01-02 06:00"])
    data = pd.DataFrame({"when": when.tz_localize("Asia/Kolkata"), "y": [1, 2, 3]})
    plot = scatter(data, "when", "y")
    assert labels(plot)[0] == "09:00\n1 Jan 2024"
    assert "00:00\n2 Jan 2024" in labels(plot)
    assert list(plot.numbers["x"]) == list(when)


@pytest.mark.parametrize("days", [["2024-01-05"], ["2024-01-05", "2024-01-06"]])
def test_whole_days_have_no_hours(days: list[str]) -> None:
    data = pd.DataFrame({"when": pd.to_datetime(days), "y": 1.0})
    assert not [t for t in labels(scatter(data, "when", "y")) if ":" in t]


# ---- where the dates stand, and what the numbers say


@pytest.mark.parametrize("kind", ["pandas", "objects", "polars"])
def test_all_kinds_of_dates_stand_at_the_same_place(kind: str) -> None:
    data: Any = DATA[["date", "value"]]
    if kind == "objects":
        data = data.assign(date=[d.date() for d in data["date"]])
    if kind == "polars":
        data = pl.from_pandas(data).with_columns(pl.col("date").cast(pl.Date))
    plot = scatter(data)
    at = sorted(float(line.get_xdata()[0]) for line in plot.axes.lines)
    assert np.diff(at).tolist() == [36, 20, 80, 102, 138]
    found = [pd.Timestamp(v) for v in plot.numbers["x"].to_list()]
    assert found == list(DATA["date"])
    if kind == "polars":
        assert plot.numbers["x"].dtype == pl.Date


def test_visits_at_dates_stand_at_their_real_distance() -> None:
    days = {_dates.number_of(dt.date.fromisoformat(d)) for d in DAYS}
    for name in ("lines", "means"):
        ax = FIGURES[name]().axes
        assert days <= {float(x) for line in ax.lines for x in line.get_xdata()}, name
    ends = [p.get_path().get_extents() for p in FIGURES["boxplot"]().axes.patches]
    assert np.allclose([(e.x0 + e.x1) / 2 for e in ends], sorted(days))


def test_the_numbers_of_means_hold_the_visit_and_not_the_place_beside_it() -> None:
    data = VISITS.assign(arm=VISITS["id"] % 2)
    plot = ts.plot.means(data, "value", time="date", id="id", by="arm")
    assert {str(d.date()) for d in plot.numbers["x"]} == set(DAYS)


def test_named_visits_keep_their_names_at_their_dates() -> None:
    names = {"Start": DAYS[0], "Middle": DAYS[3], "End": DAYS[5]}
    plot = FIGURES["lines"](levels={"date": names}, x_lines={"2024-06-01": "Cut"})
    assert labels(plot) == ["Start", "Middle", "End"]
    assert ticks(plot) == [*names.values()]


def test_steps_still_put_visits_at_equal_distances() -> None:
    plot = FIGURES["lines"](x_axis="steps")
    assert np.ptp(np.diff(plot.axes.get_xticks())) == 0
    assert labels(plot)[0].replace("\n", "") == DAYS[0]


def test_dates_on_the_vertical_axis() -> None:
    line = {"2024-06-01": "Cut"}
    plot = scatter(y="end", x="day", y_lines=line, line=True)
    assert "2025" in " ".join(labels(plot, "y")) and "\n" not in "".join(
        labels(plot, "y")
    )
    assert list(plot.numbers["y"]) == list(DATA["end"])
    assert plot.numbers["line"].dtype.kind == "M"
    assert any("slope in days" in n for n in plot.notes)


def test_a_slope_over_dates_is_per_day() -> None:
    dates, days = scatter(line=True), scatter(x="n", line=True, data=DATA.assign(
        n=(DATA["date"] - DATA["date"].min())
    ))  # fmt: skip
    assert [n.replace(" per day", "") for n in dates.notes] == list(days.notes)
    assert any("slope per day" in n for n in dates.notes)
    assert np.allclose(dates.numbers["line"], days.numbers["line"])


@pytest.mark.parametrize("name", FIGURES)
def test_a_line_at_a_date(name: str) -> None:
    for at in ("2024-06-01", dt.date(2024, 6, 1), pd.Timestamp("2024-06-01")):
        plot = FIGURES[name](x_lines={at: "Amendment"})
        ax = plot.pages[0].axes[0]
        assert any(
            {*line.get_xdata()} == {_dates.number_of(dt.date(2024, 6, 1))}
            for line in ax.lines
        )
        assert "Amendment" in [t.get_text() for t in ax.texts]


def test_the_mouse_and_the_legend_print_dates() -> None:
    assert "1: 2024-01-05, 1" in scatter()._draft.tips.values()
    plot = FIGURES["ecdf"](x_lines="2024-03-01", by="arm")
    assert plot._draft.sections[0].heads[-1].endswith(" 2024-03-01")
    plot = FIGURES["histogram"](width="month")
    first = next(iter(plot._draft.tips.values()))
    assert "2024-01-01 to below 2024-02-01: 1 of 6" in first


# ---- the bars of a histogram


def test_bars_of_a_histogram_are_months() -> None:
    plot = FIGURES["histogram"](width="month", stats="n")
    numbers = plot.numbers
    starts = [str(d.date()) for d in numbers["from"]]
    assert starts[:3] == ["2024-01-01", "2024-02-01", "2024-03-01"]
    assert starts[-1] == "2025-01-01" and len(starts) == 13
    assert list(numbers["n"]) == [1, 1, 1, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1]
    assert "Each bar = 1 month." in plot.notes


@pytest.mark.parametrize(
    "said, first, length",
    [("week", "2024-01-01", 7), ("2 weeks", "2024-01-01", 14), (30, "2024-01-05", 30)],
)
def test_other_bars_of_dates(said: Any, first: str, length: int) -> None:
    numbers = FIGURES["histogram"](width=said).numbers
    assert str(numbers["from"][0].date()) == first
    assert {d.days for d in numbers["to"] - numbers["from"]} == {length}
    assert numbers["n"].sum() == 6


def test_without_a_width_the_bars_fit_the_range() -> None:
    assert "Each bar = 1 month." not in FIGURES["histogram"](where={"day": "<3"}).notes
    long = pd.DataFrame({"d": pd.date_range("2020-01-10", "2022-06-30", freq="7D")})
    assert "Each bar = 1 month." in ts.plot.histogram(long, "d").notes


def test_a_wrong_width_of_bars() -> None:
    with pytest.raises(InputError, match='for dates write "day", "week"'):
        FIGURES["histogram"](width="moon")


# ---- bars from date to date


@pytest.mark.parametrize("name", ["swimmer", "timeline"])
def test_a_bar_holds_its_last_day(name: str) -> None:
    plot = FIGURES[name](where={"day": 3} if name == "swimmer" else {"id": 3})
    (bar,) = [p for p in plot.axes.patches if p.get_width() > 0]
    row = plot.numbers.iloc[0]
    assert bar.get_width() == (row["end"] - row["start"]).days + 1
    want = DATA.iloc[2 if name == "swimmer" else 3]
    assert (row["start"], row["end"]) == (want["date"], want["end"])
    assert plot.axes.get_xlabel() == "Date"
    assert "Bars extend from the start of the first day" in plot.notes[0]


def test_the_longest_lane_stands_at_the_top() -> None:
    plot = FIGURES["swimmer"]()
    # 44, 32, 32, 32, 30 and 1 days
    assert plot.numbers["subject"].tolist()[0] == "3"
    assert plot.numbers["subject"].tolist()[-1] == "2"


def test_marks_on_a_calendar_are_dates() -> None:
    died = DATA["end"].where(DATA["day"] == 5)
    data = DATA.assign(died=died, nobody=pd.Series([None] * 6, dtype=object))
    marks = {"Death": {"day": "died"}, "None": {"day": "nobody"}, "End": {}}
    for plot in (
        ts.plot.swimmer(data, BARS, id="id", marks=marks),
        ts.plot.timeline(data, 4, id="id", bars=BARS, marks=marks),
    ):
        rows = plot.numbers.query("part == 'mark' and mark == 'Death'" if "mark" in
                                  plot.numbers else "text == 'Death'")  # fmt: skip
        assert rows["start"].tolist() == [died[4]]
        ends = plot.numbers.query("part == 'mark'")["end"]
        assert set(ends) <= set(DATA["end"])
        assert any(
            tip.endswith("Death, 2024-09-30") for tip in plot._draft.tips.values()
        )


def test_a_timeline_starts_at_its_first_date() -> None:
    plot = ts.plot.timeline(DATA, [0, 5], id="id", bars=BARS)
    lows = [_dates.text_of(page.axes[0].get_xlim()[0]) for page in plot.pages]
    assert lows == [DAYS[0], DAYS[5]]
    plot = FIGURES["timeline"](x_axis={"min": "2024-06-01"})
    assert "Left arrow = started before 2024-06-01." in plot.notes
    old = DATA.assign(date=DATA["date"] - dt.timedelta(days=30000))
    plot = ts.plot.timeline(old, 0, id="id", bars=BARS)
    assert plot.axes.get_xlim()[0] == _dates.number_of(old["date"][0])


# ---- time differences are days


def test_a_time_difference_is_a_number_of_days() -> None:
    lengths = [31, 29, 0, 43, 31, 31]
    for data in (DATA, pl.from_pandas(DATA)):
        assert scatter(data, "length").numbers["x"].to_list() == lengths
        assert ts.plot.swimmer(data, "length", id="id").numbers["end"].max() == 43
        assert ts.summary(data, ["length"]).numbers is not None
    half = pd.DataFrame({"d": pd.to_timedelta(["36h", None]), "y": [1, 2]})
    assert scatter(half, "d", "y").numbers["x"].tolist() == [1.5]


# ---- what stops, with help


@pytest.mark.parametrize(
    "words, say",
    [
        ({"x_axis": {"ticks": "every 3"}}, 'dates. Write "every month"'),
        ({"x_axis": {"ticks": "0 to 24 by 3"}}, 'dates. Write "every month"'),
        ({"x_axis": {"ticks": [1, 2]}}, 'dates. Write "every month"'),
        ({"x_axis": {"min": 3}}, 'Write "min": "2024-01-31"'),
        ({"x_axis": "log"}, "dates have no log scale"),
        ({"x_axis": {"show": "percent"}}, '"show" is for numbers'),
        ({"x_axis": {"format": "date"}}, '"format" says how a date is written'),
        ({"x_axis": {"min": "2024-02-30"}}, "or a date such as"),
        ({"x_axis": {"min": "2025-01-01", "max": "2024-01-01"}}, "2025-01-01.* below"),
        ({"x_axis": {"min": "2024-01-01", "max": 9}}, "both be dates"),
        ({"x_axis": {"ticks": "every day"}}, "Take a larger step"),
        ({"x_lines": {5: "x"}}, "this axis holds dates"),
        ({"x_lines": ["2024-06-01", 5]}, "write the place first"),
        ({"x_lines": "2030-01-01", "x_axis": {"max": "2025-01-01"}}, "2030-01-01 lies"),
    ],
)
def test_wrong_words_for_dates(words: dict[str, Any], say: str) -> None:
    with pytest.raises(InputError, match=say):
        scatter(**words)


@pytest.mark.parametrize(
    "words, say",
    [
        ({"x_axis": {"ticks": "every month"}}, 'Write "every 3"'),
        ({"x_axis": {"ticks": ["2024-01-01"]}}, 'Write "every 3"'),
        ({"x_axis": {"min": "2024-01-01"}}, 'Write a number, "min": 0'),
        ({"x_axis": {"format": "%d"}}, '"format" is written for dates'),
        ({"x_lines": {"2024-06-01": "x"}}, "this axis holds no dates"),
    ],
)
def test_words_for_dates_on_an_axis_of_numbers(words: dict[str, Any], say: str) -> None:
    survival = {"time": "day", "event": {"day": 1}}
    for draw in (
        lambda: scatter(x="day", **words),
        lambda: ts.plot.survival(DATA, **survival, **words),
    ):
        with pytest.raises(InputError, match=say):
            draw()


@pytest.mark.parametrize(
    "draw",
    [
        lambda: scatter(x="text"),
        lambda: ts.plot.ecdf(DATA, "text"),
        lambda: ts.plot.histogram(DATA, "text"),
        lambda: ts.plot.means(DATA, "value", time="text", id="id"),
        lambda: ts.plot.swimmer(DATA, {"start": "text", "end": "end"}, id="id"),
        lambda: ts.plot.timeline(DATA, 3, id="id", bars={"start": "text"}),
    ],
)
def test_text_is_no_date(draw: Any) -> None:
    with pytest.raises(InputError, match=r"pd\.to_datetime\(.*str\.to_date\(\)"):
        draw()


@pytest.mark.parametrize(
    "draw",
    [
        lambda: ts.plot.survival(DATA, time="date", event={"day": 1}),
        lambda: ts.plot.cumulative_incidence(
            DATA, time="date", event={"day": 1}, competing={"day": 2}
        ),
        lambda: ts.plot.waterfall(DATA, "date", id="id"),
        lambda: ts.plot.qq(DATA, "date"),
        lambda: ts.plot.bland_altman(DATA, "date", "end"),
        lambda: ts.plot.roc(DATA, "date", event={"arm": "a"}),
        lambda: ts.plot.spider(DATA, "value", "date", id="id"),
        lambda: ts.plot.dose_response(DATA, "value", dose="date"),
        lambda: ts.plot.boxplot(DATA, "date"),
        lambda: ts.plot.means(DATA, "date", time="day", id="id"),
        lambda: ts.plot.profile(DATA, 3, id="id", panels={"A": BARS}),
    ],
)
def test_figures_without_a_calendar_say_what_to_do(draw: Any) -> None:
    say = r'it holds dates\. Calculate the days first: df\["days"\] = df\["end"\] - '
    with pytest.raises(InputError, match=say):
        draw()


@pytest.mark.parametrize(
    "draw, say",
    [
        (lambda: FIGURES["swimmer"](marks={"X": {"day": "day"}}), "Use dates every"),
        (lambda: FIGURES["timeline"](marks={"X": {"day": "day"}}), "Use dates every"),
        (lambda: FIGURES["swimmer"](inner_bars="day"), "Use dates everywhere"),
        (
            lambda: ts.plot.swimmer(DATA, "day", id="id", marks={"X": {"day": "date"}}),
            "Use dates everywhere",
        ),
        (
            lambda: ts.plot.spider(
                DATA, "value", "day", id="id", marks={"X": {"day": "date"}}
            ),
            "Use dates everywhere",
        ),
        (lambda: ts.plot.swimmer(DATA, "end", id="id"), "needs its start too"),
        (lambda: ts.plot.swimmer(DATA, {"end": "end"}, id="id"), 'needs a "start"'),
        (lambda: FIGURES["swimmer"](time_unit="days"), "time_unit=: the data hold"),
        (lambda: FIGURES["timeline"](show_in="months"), "show_in=: the data hold"),
        (lambda: FIGURES["lines"](apart=DAYS[5]), "give this visit a name"),
    ],
)
def test_dates_and_numbers_do_not_mix(draw: Any, say: str) -> None:
    with pytest.raises(InputError, match=say):
        draw()


def test_boxes_without_room_stand_at_equal_distances_unless_dates_are_asked() -> None:
    dates = [dt.date(2024, 1, d) for d in (1, 2, 3, 4)] + [dt.date(2025, 6, 1)]
    data = pd.DataFrame(
        [(i, d, i, g) for i, (d, g) in enumerate(itertools.product(dates * 5, "abc"))],
        columns=["id", "d", "y", "g"],
    )
    words: dict[str, Any] = {"time": "d", "id": "id", "by": "g"}
    plot = ts.plot.boxplot(data, "y", **words)
    assert np.ptp(np.diff(plot.axes.get_xticks())) == 0
    assert "The axis of d is not drawn to scale." in plot.notes
    assert labels(plot)[-1].replace("\n", "") == "2025-06-01"
    with pytest.raises(InputError, match="have no room side by side"):
        ts.plot.boxplot(data, "y", **words, x_axis={"ticks": "every month"})
