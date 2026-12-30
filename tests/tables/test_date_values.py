"""Dates in a table, and the time between two dates.

The expected dates are counted by hand from the few values.
"""

import datetime as dt

import pandas as pd
import polars as pl
import pytest

import tabsummary as ts

DAYS = ["2024-01-01", "2024-01-02", "2024-01-04", "2024-01-31", "2024-03-01"]


def people():
    first = pd.to_datetime([*DAYS, None])
    return pd.DataFrame({"id": range(6), "start": first, "arm": list("AAAAAA")})


def texts(table, column="A"):
    frame = table.frame
    return dict(zip(frame["label"].str.strip(), frame[column], strict=True))


def test_a_date_has_a_median_by_default():
    table = ts.summary(people(), ["start"], by="arm")
    assert texts(table) == {
        "start": "",
        "n": "5",
        "Median": "2024-01-04",
        "Min, Max": "2024-01-01, 2024-03-01",
    }


def test_the_middle_of_dates_is_a_date():
    table = ts.summary(people(), ["start"], by="arm").stats(
        ["mean", "median (q1, q3)", "p90"]
    )
    # Days after the first: 0, 1, 3, 30, 60. The mean, 18.8, is within 19 January.
    assert texts(table) == {
        "start": "",
        "Mean": "2024-01-19",
        "Median (Q1, Q3)": "2024-01-04 (2024-01-02, 2024-01-31)",
        "P90": "2024-03-01",
    }
    kept = table.numbers.set_index("statistic")["text"]
    assert kept["median"] == "2024-01-04"
    assert any(note.startswith("start: missing in 1 row (") for note in table.notes)


def test_python_dates_polars_and_times_of_day():
    data = people().dropna()
    own = data.assign(start=data.start.dt.date)
    want = ts.summary(data, ["start"], by="arm").frame
    assert ts.summary(own, ["start"], by="arm").frame.equals(want)
    other = pl.DataFrame(own.to_dict("list"))
    assert ts.summary(other, ["start"], by="arm").frame.rows() == [
        *want.itertuples(index=False, name=None)
    ]
    timed = data.assign(start=data.start + dt.timedelta(hours=9, minutes=30))
    table = ts.summary(timed, ["start"], by="arm").stats("median")
    assert texts(table) == {"start, median": "2024-01-04 09:30:00"}


def test_a_spread_of_dates_stops_with_help_if_asked_for():
    table = ts.summary(people(), ["start"], by="arm")
    with pytest.raises(ts.InputError, match=r"'sd'.*start holds dates.*n, mean"):
        str(table.stats({"start": ["n", "mean (sd)"]}))
    # A rule for all columns uses what fits.
    assert texts(table.stats(["n", "mean (sd)"])) == {"start, n": "5"}


def test_the_style_of_a_date():
    table = ts.summary(people(), ["start"], by="arm").stats("min, max")
    said = table.precision(date="%d %b %Y")
    assert texts(said)["start, min, max"] == "01 Jan 2024, 01 Mar 2024"
    with pytest.raises(ts.InputError, match="%d %b %Y"):
        table.precision(date=".1f")
    described = ts.describe(people(), ["start"]).precision(date="%d.%m.%Y")
    assert "01.03.2024" in str(described)


def test_the_time_between_two_dates_is_a_number_of_days():
    data = people().dropna().assign(end=pd.Timestamp("2024-03-31"), died=1)
    data["time"] = data.end - data.start
    data["days"] = [90, 89, 87, 60, 30]
    want = ts.summary(data, {"days": "Time"}, by="arm")
    assert ts.summary(data, {"time": "Time"}, by="arm").frame.equals(want.frame)
    plain = pl.DataFrame({"arm": ["A"] * 2, "t": [dt.timedelta(1), dt.timedelta(4)]})
    assert ts.summary(plain, ["t"], by="arm").stats("mean").cell("t, mean", "A") == (
        "2.5"
    )
    lived = [
        ts.survival(data, time=name, event={"died": 1}, labels={name: "T"}, by="arm")
        for name in ("time", "days")
    ]
    assert str(lived[0]) == str(lived[1])
    assert lived[0].cell("Median (95% CI)", "A") == "87 (30, 90)"


def test_text_that_looks_like_dates_says_what_to_do():
    data = pd.DataFrame({"start": pd.date_range("2024-01-01", periods=90)})
    with pytest.raises(ts.InputError, match=r"pd\.to_datetime"):
        str(ts.summary(data.astype(str), ["start"]))


def test_the_middle_of_different_times_of_day():
    """10:00 and 16:00 on one day: 13:00 is in the middle."""
    start = pd.to_datetime(["2024-01-01 10:00", "2024-01-01 16:00"])
    data = pd.DataFrame({"start": start, "arm": ["A", "A"]})
    table = ts.summary(data, ["start"], by="arm").stats("median")
    assert texts(table) == {"start, median": "2024-01-01 13:00:00"}
