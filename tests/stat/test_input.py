"""What a statistic accepts as numbers, and what it refuses."""

from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabular_summary import InputError
from tabular_summary.stat._input import numbers


@pytest.mark.parametrize(
    "values",
    [
        np.ma.array([1.0, 2.0, 3.0], mask=[0, 1, 0]),
        np.ma.array([1, 2, 3], mask=[0, 1, 0]),
        [1, None, 3.0],
        (1, np.nan, Decimal(3)),
        pd.Series([1, None, 3], dtype="Int64"),
        pl.Series([1, None, 3]),
    ],
)
def test_a_hidden_or_missing_value_is_never_counted(values):
    assert numbers(values).tolist() == [1.0, 3.0]
    kept = numbers(values, keep_missing=True)
    assert np.isnan(kept[1]) and kept[[0, 2]].tolist() == [1.0, 3.0]


@pytest.mark.parametrize(
    "values",
    [
        ["1", "2"],
        np.array(["1", "2"]),
        pd.Series(["1", "2"]),
        np.array(["2020-01-01"], "M8[D]"),
        np.array([5], "m8[D]"),
        [np.datetime64("2020-01-01")],
        [date(2020, 1, 1)],
        pd.Series(pd.to_datetime(["2020-01-01"])),
        np.array(["1", 2], dtype=object),
        [1 + 2j],
    ],
)
def test_texts_and_dates_are_no_numbers(values):
    with pytest.raises(InputError, match="x holds"):
        numbers(values)


def test_yes_and_no_count_as_one_and_zero():
    assert numbers([True, False, None]).tolist() == [1.0, 0.0]


def test_the_zero_of_a_transport_file_is_zero():
    assert numbers([5.4e-79, 1]).tolist() == [0.0, 1.0]
