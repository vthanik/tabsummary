"""Dates on an axis: they stand true to scale, and the marks are starts of a calendar.

What no test here sees: that the marks look good. Look at a figure for that.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reading import drawn

import tabsummary as ts
from tabsummary._errors import InputError
from tabsummary._old_plot import _dates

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


FIGURES: dict[str, Any] = {
    "concentration": lambda **w: ts.plot.concentration(
        VISITS, "value", time="date", id="id", scale="linear", **w
    ),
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


def test_starts_of_years_and_of_months_that_do_not_fill_a_year() -> None:
    a, b = (_dates.number_of(dt.date(y, 2, 1)) for y in (2019, 2031))
    years = [_dates.text_of(v)[:4] for v in _dates.starts((5, "year"), a, b)]
    assert years == ["2020", "2025", "2030"]
    five = _dates.starts((5, "month"), a, a + 400)
    assert [_dates.text_of(v)[:7] for v in five] == ["2019-02", "2019-07", "2019-12"]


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


# ---- where the dates stand, and what the numbers say


def test_visits_at_dates_stand_at_their_real_distance() -> None:
    days = {_dates.number_of(dt.date.fromisoformat(d)) for d in DAYS}
    ax = FIGURES["concentration"]().axes
    assert days <= {float(x) for line in ax.lines for x in line.get_xdata()}


def test_named_visits_keep_their_names_at_their_dates() -> None:
    names = {"Start": DAYS[0], "Middle": DAYS[3], "End": DAYS[5]}
    said = {"levels": {"date": names}, "x_lines": {"2024-06-01": "Cut"}}
    plot = FIGURES["concentration"](**said)
    assert labels(plot) == ["Start", "Middle", "End"]
    assert ticks(plot) == [*names.values()]


def test_steps_still_put_visits_at_equal_distances() -> None:
    plot = FIGURES["concentration"](x_axis="steps")
    assert np.ptp(np.diff(plot.axes.get_xticks())) == 0
    assert labels(plot)[0].replace("\n", "") == DAYS[0]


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
    assert not any("extend" in note for note in plot.notes)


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


# ---- what stops, with help


@pytest.mark.parametrize(
    "draw",
    [
        lambda: ts.plot.lines(DATA, "value", x="text", id="id"),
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
        lambda: ts.plot.waterfall(DATA, "date", id="id"),
        lambda: ts.plot.qq(DATA, "date"),
        lambda: ts.plot.bland_altman(DATA, "date", "end"),
        lambda: ts.plot.roc(DATA, "date", event={"arm": "a"}),
        lambda: ts.plot.spider(DATA, "value", "date", id="id"),
        lambda: ts.plot.dose_response(DATA, "value", dose="date"),
        lambda: ts.plot.lines(DATA, "date", x="day", id="id"),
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
    ],
)
def test_dates_and_numbers_do_not_mix(draw: Any, say: str) -> None:
    with pytest.raises(InputError, match=say):
        draw()
