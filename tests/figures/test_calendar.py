"""Dates on an axis: they stand true to scale, and the marks are starts of a calendar.

What no test here sees: that the marks look good. Look at a figure for that.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary._errors import InputError
from tabsummary.plot import _dates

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
BARS = {"start": "date", "end": "end"}

# ---- the marks


def test_starts_of_years_and_of_months_that_do_not_fill_a_year() -> None:
    a, b = (_dates.number_of(dt.date(y, 2, 1)) for y in (2019, 2031))
    years = [_dates.text_of(v)[:4] for v in _dates.starts((5, "year"), a, b)]
    assert years == ["2020", "2025", "2030"]
    five = _dates.starts((5, "month"), a, a + 400)
    assert [_dates.text_of(v)[:7] for v in five] == ["2019-02", "2019-07", "2019-12"]


def test_every_minute_comes_back_as_it_was() -> None:
    start = dt.datetime(2024, 2, 29)
    for i in range(1440):
        date = start + dt.timedelta(minutes=i)
        assert _dates.date_of(_dates.number_of(date)) == date


# ---- what stops, with help


def test_text_is_no_date() -> None:
    with pytest.raises(InputError, match=r"pd\.to_datetime\(.*str\.to_date\(\)"):
        ts.plot.lines(DATA, "value", x="text", id="id")


@pytest.mark.parametrize(
    "draw",
    [
        lambda: ts.plot.waterfall(DATA, "date", id="id"),
        lambda: ts.plot.spider(DATA, "value", x="date", id="id"),
        lambda: ts.plot.lines(DATA, "date", x="day", id="id"),
        lambda: ts.plot.profile(DATA, 3, id="id", panels={"A": BARS}),
    ],
)
def test_figures_without_a_calendar_say_what_to_do(draw: Any) -> None:
    say = r'it holds dates\. Calculate the days first: df\["days"\] = df\["end"\] - '
    with pytest.raises(InputError, match=say):
        draw()


def test_dates_and_numbers_do_not_mix() -> None:
    marks = {"X": {"day": "date"}}
    with pytest.raises(InputError, match="Use dates everywhere"):
        ts.plot.spider(DATA, "value", x="day", id="id", marks=marks)
