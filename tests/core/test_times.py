"""`at=` and the marks of an axis are written the same way."""

import pytest

from tabular_summary import InputError
from tabular_summary._words import read_times


@pytest.mark.parametrize(
    ("at", "times"),
    [
        ("every 3", (3, 6, 9)),
        ("Every 2.5", (2.5, 5, 7.5, 10)),
        ("0 to 24 by 12", (0, 12, 24)),
        ("0 to 0.3 by 0.1", (0, 0.1, 0.2, 0.3)),
        ("24 to 0 by 12", (24, 12, 0)),
        ("0 to 10 by 4", (0, 4, 8)),
        ([3, 6], (3, 6)),
        (range(0, 10, 3), (0, 3, 6, 9)),
        (5, (5,)),
        ("every 20", ()),
    ],
)
def test_all_ways_to_write_times(at, times):
    assert read_times(at, 10) == times


@pytest.mark.parametrize("at", ["every 0", "0 to 5 by -1", "every -3", "3", ["x"], []])
def test_what_is_not_clear_stops_with_an_example(at):
    with pytest.raises(InputError, match=r"at="):
        read_times(at, 10)
