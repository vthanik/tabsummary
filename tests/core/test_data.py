"""Odd data: what is missing, the same, a mistake, or a rule."""

import datetime as dt
import decimal

import numpy as np
import pandas as pd
import polars as pl
import pytest
from make import PEOPLE, labels

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary._data import Data, plain, same_value, text_of


def frame(**columns):
    return pd.DataFrame(columns)


@pytest.mark.parametrize(
    ("value", "want"),
    [
        (None, None),
        (float("nan"), None),
        (pd.NA, None),
        (pd.NaT, None),
        ("", None),
        ("  ", None),
        (" F ", " F "),
        (np.float64(1.5), 1.5),
        (np.int64(3), 3),
        (5.4e-79, 0.0),  # how pandas reads the zero of a SAS file
        (-5.4e-79, 0.0),
        (1e-60, 1e-60),
        (decimal.Decimal("2.5"), 2.5),
        (True, True),
        (dt.date(2024, 1, 2), dt.date(2024, 1, 2)),
    ],
)
def test_all_kinds_of_nothing_are_none(value, want):
    found = plain(value)
    assert found == want or (found is None and want is None)
    assert isinstance(found, float) == isinstance(want, float)


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (True, "Yes"),
        (False, "No"),
        (1.0, "1"),
        (1.5, "1.5"),
        (3, "3"),
        (" F ", "F"),
        (dt.datetime(2024, 1, 2), "2024-01-02"),
        (dt.datetime(2024, 1, 2, 3, 4), "2024-01-02 03:04:00"),
        (dt.date(2024, 1, 2), "2024-01-02"),
    ],
)
def test_how_a_value_prints(value, text):
    assert text_of(value) == text


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        (1, 1.0, True), ("1", 1, True), (1.0, "1", True), ("F", "F ", True),
        ("Y", "y", False), (True, 1, False), (True, True, True), (1, True, False),
        ("a", "b", False), (dt.date(2024, 1, 2), "2024-01-02", True),
    ],
)  # fmt: skip
def test_what_is_the_same_value(a, b, same):
    assert same_value(a, b) is same


# ---- where=


ROWS = frame(
    age=[60, 65, 70, None],
    sex=["F", "M", None, "F"],
    text=["60", "65", "70", "80"],
    when=pd.to_datetime(["2024-01-01", "2024-02-01", None, "2024-03-01"]),
    flag=["Y", "", "Y", None],
    iso=["2024-01-01", "2024-02-01T10:30", None, "2024-03"],
)


@pytest.mark.parametrize(
    ("where", "rows"),
    [
        (None, [0, 1, 2, 3]),
        ({}, [0, 1, 2, 3]),
        ({"sex": "F"}, [0, 3]),
        ({"sex": ["F", "M"]}, [0, 1, 3]),
        ({"sex": None}, [2]),
        ({"sex": ["F", None]}, [0, 2, 3]),
        ({"flag": None}, [1, 3]),  # "" is nothing, as in SAS
        ({"age": ">=65"}, [1, 2]),
        ({"age": ">60, <70"}, [1]),
        ({"age": "< 65.5"}, [0, 1]),
        ({"age": ">.5"}, [0, 1, 2]),
        ({"age": ">=6e1"}, [0, 1, 2]),
        ({"age": 65}, [1]),
        ({"age": "65"}, [1]),
        ({"age": [60, ">=70"]}, [0, 2]),
        ({"text": ">=70"}, [2, 3]),  # numbers that are written as text
        ({"text": 65}, [1]),
        ({"when": dt.datetime(2024, 1, 1)}, [0]),
        ({"when": "2024-02-01"}, [1]),
        ({"sex": "F", "age": ">=60"}, [0]),
        ({"sex": "!=F"}, [1, 2]),  # as in Python: an empty cell is not F
        ({"sex": "!= F"}, [1, 2]),
        ({"sex": "!="}, [0, 1, 3]),
        ({"flag": "!="}, [0, 2]),
        ({"sex": ["!=F", "!=M"]}, [2]),
        ({"sex": ["!=F", "!="]}, [1]),
        ({"age": "!=65"}, [0, 2, 3]),
        ({"age": ["!=65", "!="]}, [0, 2]),
        ({"when": "!=2024-02-01"}, [0, 2, 3]),
        ({"when": ">=2024-02-01"}, [1, 3]),
        ({"when": ">2024-01-01, <2024-03-01"}, [1]),
        ({"when": "<=2024-02"}, [0, 1]),  # a whole month
        ({"iso": ">=2024-02-01"}, [1, 3]),
        ({"iso": "<=2024-02-01"}, [0, 1]),  # the whole day, whatever the hour
        ({"iso": ">2024-02-01T08:00"}, [1, 3]),
    ],
)
def test_which_rows(where, rows):
    assert np.flatnonzero(Data(ROWS).where(where)).tolist() == rows
    assert np.flatnonzero(Data(pl.from_pandas(ROWS)).where(where)).tolist() == rows


def test_a_value_that_looks_like_a_rule_is_a_value_first():
    data = Data(frame(group=["<65", ">=65", "<65"]))
    assert data.where({"group": "<65"}).tolist() == [True, False, True]


@pytest.mark.parametrize(
    ("where", "say"),
    [
        ({"SEX": "F"}, "no column 'SEX'. Did you mean 'sex'"),
        ("sex", "is a dictionary"),
        ({"sex": {"F": 1}}, "not a dictionary"),
        ({"sex": ">=65"}, "needs a column of numbers"),
        ({"age": ">=sixty"}, "is no rule for age"),
        ({"age": "≥65"}, "is no rule for age"),
        ({"age": "=65"}, "is no rule for age"),
        ({"when": ">=January"}, "is no rule for when.*'>=2024-01-31'"),
        ({"when": ">=65"}, "is no rule for when.*'>=2024-01-31'"),
        ({"sex": ">=2024-01-01"}, "needs a column of dates, but sex holds 'F'"),
        ({"age": ">=2024-01-01"}, "needs a column of dates, but age holds"),
        ({"sex": ["F", "!=M"]}, "either the values that you want, or"),
        ({"sex": ["!=F", None]}, "either the values that you want, or"),
    ],
)
def test_a_wrong_condition_stops_with_help(where, say):
    with pytest.raises(InputError, match=say):
        Data(ROWS).where(where)


def test_a_typing_mistake_stops_but_a_value_of_nobody_only_warns():
    data = Data(frame(status=["SEVERE", "MODERATE"], visit=["Week 2", "Week 12"]))
    with pytest.raises(InputError, match="Did you mean 'SEVERE'"):
        data.where({"status": "SEVER"})
    with pytest.raises(InputError, match="Did you mean 'SEVERE'"):
        data.where({"status": "severe"})
    with pytest.warns(SummaryWarning, match="never holds 'MILD', so the count is 0"):
        assert not data.where({"status": "MILD"}).any()
    with pytest.warns(SummaryWarning, match="never holds 'Week 4'"):
        data.where({"visit": "Week 4"})


def test_not_equal_to_a_value_that_is_not_there():
    data = Data(frame(status=["SEVERE", "MODERATE"]))
    with pytest.raises(InputError, match="Did you mean 'SEVERE'"):
        data.where({"status": "!=SEVER"})
    with pytest.warns(SummaryWarning, match="never holds 'MILD', so nothing is left"):
        assert data.where({"status": "!=MILD"}).all()


def test_part_of_a_date_counts_only_if_it_is_clear():
    data = Data(frame(day=["2024-02", "2024-01", "2024", "2024-02-20", "--02-03"]))
    say = r"3 values of day are only a part of a date \('2024-02', '2024', '--02-03'\)"
    with pytest.warns(SummaryWarning, match=say):
        found = data.where({"day": ">=2024-02-10"})
    assert found.tolist() == [False, False, False, True, False]
    data = Data(frame(day=["2024-02-03", "2024-01", "2023"]))
    assert data.where({"day": "<2024-02-10, >=2024"}).tolist() == [True, True, False]
    assert data.where({"day": ">=2024"}).tolist() == [True, True, False]


def test_a_known_category_without_rows_is_no_mistake():
    kind = pd.CategoricalDtype(["SEVERE", "SEVERER"])
    data = Data(frame(status=pd.Series(["SEVERER"] * 2, dtype=kind)))
    with pytest.warns(SummaryWarning, match="so the count is 0"):
        data.where({"status": "SEVERE"})
    with pytest.raises(InputError, match="Did you mean"):
        data.where({"status": "SEVEREE"})


# ---- the table itself


def test_what_is_no_table_stops():
    with pytest.raises(InputError, match=r"not 'LazyFrame'\. Write .collect"):
        ts.summary(pl.from_pandas(PEOPLE).lazy(), "age")
    with pytest.raises(InputError, match="pandas or Polars, not 'dict'"):
        ts.summary({"age": [1]}, "age")


def test_two_columns_with_one_name_stop():
    twice = pd.DataFrame([[1, 2]], columns=["age", "age"])
    with pytest.raises(InputError, match="two columns 'age'"):
        ts.summary(twice, "age")
    with pytest.raises(InputError, match="two columns '1'"):
        ts.summary(pd.DataFrame([[1, 2]], columns=["1", 1]), "1")


def test_names_that_are_numbers():
    wide = pd.DataFrame({1: [1, 2, 3], 2020: ["a", "b", "a"]})
    found = ts.summary(wide, 1, by="2020").stats("mean")
    assert found.cell("1, mean", "a") == "2.0"


def test_a_column_with_lists_stops():
    with pytest.raises(InputError, match="holds lists"):
        ts.summary(frame(x=[[1], [2]]), "x")


def test_text_where_numbers_are_needed_stops():
    with pytest.raises(InputError, match="must hold numbers, but it holds 'a'"):
        Data(frame(x=["1", "a"])).floats("x")
    assert Data(frame(x=["1", None])).floats("x")[0] == 1


def test_small_numbers_of_a_32_bit_column_print_as_they_were():
    found = ts.summary(frame(x=np.array([5.1, 5.1], np.float32)), "x")
    assert found.stats("min").cell("x, min") == "5.1"


def test_decimals_of_a_database_are_numbers():
    x = [decimal.Decimal("1.50"), decimal.Decimal("2.50")]
    for native in (frame(x=x), pl.DataFrame({"x": x})):
        assert ts.summary(native, "x").stats("mean").cell("x, mean") == "2.00"


# ---- names of columns


def test_where_the_label_comes_from():
    own = PEOPLE.copy()
    own.attrs["labels"] = {"age": " Age (years) ", "weight": "", "sex": None}
    assert labels(ts.summary(own, ["age", "weight", "sex"]))[0] == "Age (years)"
    assert "weight" in labels(ts.summary(own, ["age", "weight"]))
    said = ts.summary(own, ["age"], labels={"age": "Years"})
    assert labels(said)[0] == "Years"
    assert labels(ts.summary(own, {"age": "Own"}, labels={"age": "Years"}))[0] == "Own"


def test_polars_takes_labels():
    found = ts.summary(pl.from_pandas(PEOPLE), "age", labels={"age": "Age (years)"})
    assert labels(found)[0] == "Age (years)"


def test_subject_data_keeps_labels_that_a_merge_loses():
    people = ts.subject_data(PEOPLE, id="id", by="arm", labels={"age": "Age (years)"})
    merged = pd.DataFrame({"id": [1, 2]}).merge(PEOPLE, on="id")
    assert merged.attrs == {}
    assert labels(people.summary(merged, ["age"]))[0] == "Age (years)"
    assert labels(people.summary(["age"]))[0] == "Age (years)"


def test_which_label_wins_in_subject_data():
    named = PEOPLE.copy()
    named.attrs["labels"] = {"age": "from the subjects"}
    lab = pd.DataFrame({"id": [1, 2], "age": [1, 2]})
    people = ts.subject_data(named, id="id")
    assert labels(people.summary(lab, "age"))[0] == "from the subjects"
    lab.attrs["labels"] = {"age": "of the table"}
    assert labels(people.summary(lab, "age"))[0] == "of the table"
    said = ts.subject_data(named, id="id", labels={"age": "said once"})
    assert labels(said.summary(lab, "age"))[0] == "said once"
    assert labels(said.summary(lab, "age", labels={"age": "said here"}))[0] == (
        "said here"
    )
    assert labels(said.summary("age", labels={"age": "said here"}))[0] == "said here"


def test_the_partner_with_the_order():
    data = Data(
        frame(
            visit=["Week 2", "Baseline", "Week 2"], visitN=[2, 0, 2],
            arm=["a", "b", "a"], armN=[1, 1, 2],
            place=["x", "y", None], placeN=[1, None, 3],
            text=["x", "y", "z"], textN=["1", "2", "3"],
        )
    )  # fmt: skip
    assert data.partner("visit") == {"Week 2": 2, "Baseline": 0}
    # A text with two numbers takes the one that most rows have, then the smaller
    assert data.partner("arm") == {"a": 1, "b": 1}
    assert data.partner("arm", strict=True) is None
    assert data.partner("place") == {"x": 1, "y": np.inf}  # without a number: last
    assert data.partner("place", strict=True) is None
    assert data.partner("text") is None  # the partner holds text
    assert data.partner("visitN") is None
    many = frame(site=[*"aabbc"], siteN=[1, 2, 3, 4, 5])
    assert Data(many).partner("site") is None  # these numbers say something else


@pytest.mark.parametrize("kind", ["text", "time"])
def test_a_limit_can_be_a_time_of_the_day(kind: str) -> None:
    texts = ["07:00:00", "08:30:00", "08:30:45", "20:15:30", None]
    times = [t and dt.time.fromisoformat(t) for t in texts]
    values = times if kind == "time" else texts
    data = Data(pd.DataFrame({"ATM": values}))

    def rows(want: str) -> list[int]:
        return [int(i) for i in np.flatnonzero(data.where({"ATM": want}))]

    assert rows(">=08:30") == [1, 2, 3]
    assert rows("<8:30") == [0]
    assert rows("<=08:30") == [0, 1, 2]  # the whole minute
    assert rows(">08:30:00") == [2, 3]
    assert rows(">=08:00, <20:00") == [1, 2]


def test_a_limit_of_a_time_needs_a_column_of_times() -> None:
    data = Data(pd.DataFrame({"DAY": ["2024-01-31"], "AT": ["2024-01-31T08:30"]}))
    for name in ("DAY", "AT"):
        with pytest.raises(InputError, match="needs a column of times"):
            data.where({name: ">=08:30"})
    clock = Data(pd.DataFrame({"ATM": ["08:30"]}))
    with pytest.raises(InputError, match="needs a column of dates"):
        clock.where({"ATM": ">=2024-01-31"})


def test_a_limit_can_hold_a_date_and_a_time() -> None:
    texts = ["2024-03-04T07:00", "2024-03-04T08:30", "2024-03-05T06:00"]
    for values in (texts, [dt.datetime.fromisoformat(t) for t in texts]):
        data = Data(pd.DataFrame({"AT": values}))
        assert [*data.where({"AT": ">=2024-03-04 08:30"})] == [False, True, True]
        day = data.where({"AT": ">=2024-03-04, <=2024-03-04"})
        assert [*day] == [True, True, False]


@pytest.mark.parametrize("make", [pd.DataFrame, pl.DataFrame])
def test_the_fast_way_for_numbers_gives_the_same_codes(make):
    """Numbers are read at once, everything else value by value."""
    rng = np.random.default_rng(1)
    floats = rng.integers(0, 9, 50) / 4
    floats[[3, 7]] = np.nan
    floats[[4, 9, 11, 12]] = 5.397605e-79, np.inf, -0.0, -np.inf
    columns = {"x": floats, "k": rng.integers(-5, 5, 50), "big": np.arange(50) + 2**60}
    data = Data(make(columns))
    for name in columns:
        fast = data._codes_of_numbers(name, "columns")
        assert fast is not None
        seen = {}
        values = data.values(name)
        slow = [-1 if v is None else seen.setdefault(v, len(seen)) for v in values]
        assert fast[0].tolist() == slow
        assert fast[1] == [*seen] and [*map(type, fast[1])] == [*map(type, seen)]
