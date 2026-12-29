"""``bars_at=``: vertical intervals of a curve at chosen times."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from reading import check_readable
from test_numbers_below import SAID, curves
from test_rules import PEOPLE, UP

import tabular_summary as ts
from tabular_summary import InputError, stat

TIMES = [56, 112, 224]


def bars(plot: Any) -> list[tuple[float, float, float]]:
    out = []
    for ax in plot.pages[0].axes:
        for line in ax.lines:
            if line.get_gid() == "bar" or line.get_marker() == "_":
                x, y = line.get_data()
                out.append((x[0], *y))
    return out


@pytest.mark.parametrize("one_minus", [False, True])
def test_bars_of_a_survival_curve(one_minus: bool) -> None:
    plot = curves("survival", bars_at=TIMES, one_minus=one_minus, legend_numbers=False)
    want = []
    for _, own in PEOPLE.groupby("arm"):
        curve = stat.survival.kaplan_meier(own["days"], own["end"] == 1)
        for answer, at in zip(curve.at(TIMES), TIMES, strict=True):
            low, high = 100 * answer.conf_low, 100 * answer.conf_high
            if low != low:  # nobody had the event yet
                continue
            want.append((at, 100 - high, 100 - low) if one_minus else (at, low, high))
    found = bars(plot)
    assert len(found) == len(want) >= 6
    np.testing.assert_allclose(found, want)
    level = "Vertical bars = 95% CI at 56, 112 and 224 days."
    assert level in plot.notes
    assert "Kaplan-Meier estimates with 95% CI (log-log method)." in plot.notes
    check_readable(plot)


def test_bars_of_a_cumulative_incidence() -> None:
    plot = curves("cumulative_incidence", bars_at=112, confidence=0.9)
    rows = plot.numbers
    last = rows[rows["time"] <= 112].groupby("group").last(skipna=False)
    want = 100 * last[["conf_low", "conf_high"]].dropna().to_numpy()
    assert len(want) == 2
    np.testing.assert_allclose([one[1:] for one in bars(plot)], want)
    assert "Vertical bars = 90% CI at 112 days." in plot.notes


def test_the_axis_holds_the_bars() -> None:
    plot = curves("cumulative_incidence", bars_at=TIMES)
    assert plot.axes.get_ylim()[1] >= max(high for *_, high in bars(plot))


def test_bars_of_groups_stand_beside_each_other() -> None:
    plot = curves("survival", bars_at=[224])
    boxes = [
        line.get_window_extent()
        for line in plot.pages[0].axes[0].lines
        if line.get_marker() == "_"
    ]
    middles = [(b.x0 + b.x1) / 2 for b in boxes]
    assert len(middles) == 3 and min(np.diff(middles)) > 2


def test_a_table_draws_them_too() -> None:
    table = ts.survival(PEOPLE, time="days", **UP, **SAID)
    assert len(bars(table.plot(bars_at=[224]))) == 3


def test_a_time_without_an_interval_is_told() -> None:
    few = PEOPLE[(PEOPLE["arm"] != "Arm A") | (PEOPLE["days"] < 100)]
    plot = ts.plot.survival(few, time="days", **UP, **SAID, bars_at=[224])
    assert len(bars(plot)) == 2
    assert "Not estimable: 95% CI at 224 days for Arm A." in plot.notes


@pytest.mark.parametrize("said", ["ticks", True, [], [-3], [10, "x"]])
@pytest.mark.parametrize("name", ["survival", "cumulative_incidence"])
def test_errors_say_what_to_write(name: str, said: Any) -> None:
    with pytest.raises(InputError, match=r"bars_at=: write times, bars_at=\[30, 60\]"):
        curves(name, bars_at=said)
