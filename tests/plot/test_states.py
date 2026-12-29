"""States over time: each area is recounted from the periods at many moments."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

RNG = np.random.default_rng(8)
ORDER = ["Dead", "Stopped", "On treatment"]


def _periods() -> pd.DataFrame:
    rows = []
    for i in range(80):
        cuts = [0.0, *np.sort(RNG.uniform(0, 100, RNG.integers(0, 3))), 100.0]
        if i % 4 == 0:
            cuts[-1] = float(RNG.uniform(cuts[-2], 100))  # left early
        names = ["On treatment", "Stopped", "Dead"]
        for name, a, b in zip(names, cuts, cuts[1:], strict=False):
            rows.append(
                {"id": i, "arm": "AB"[i % 2], "state": name, "from": a, "to": b}
            )
    return pd.DataFrame(rows)


DATA = _periods()
SAID = {"start": "from", "end": "to", "id": "id"}


def test_areas_are_the_percent_of_those_followed() -> None:
    plot = ts.plot.states(DATA, "state", **SAID, by="arm", levels={"state": ORDER})
    rows = plot.numbers
    for (arm, at), own in rows.groupby(["group", "time"]):
        now = DATA[(DATA["arm"] == arm) & (DATA["from"] <= at + 1e-8)]
        now = now[now["to"] > at + 1e-8]
        assert set(own["at_risk"]) == {len(now)}
        count = now["state"].value_counts()
        assert dict(zip(own["state"], own["n"], strict=True)) == {
            s: count.get(s, 0) for s in ORDER
        }
        assert own["percent"].sum() == pytest.approx(100)
    # The highest edge of each area is the sum of the states below it.
    axes = plot.pages[0].axes
    assert [ax.get_title(loc="left") for ax in axes] == ["A (N = 40)", "B (N = 40)"]
    for ax, (_, own) in zip(axes, rows.groupby("group"), strict=True):
        last = own[own["time"] == own["time"].max()].set_index("state")["percent"]
        assert [a.get_label() for a in ax.collections] == ORDER
        for i, area in enumerate(ax.collections):
            corners = area.get_paths()[0].vertices
            end = corners[corners[:, 0] == corners[:, 0].max()][:, 1]
            assert end.max() == pytest.approx(last[ORDER[: i + 1]].sum())
            assert end.min() == pytest.approx(last[ORDER[:i]].sum())
    check_readable(plot)


def test_numbers_at_risk_stand_below_and_can_be_left_out() -> None:
    more = {**SAID, "x_axis": {"ticks": "every 25"}}
    plot = ts.plot.states(DATA, "state", **more)
    want = [80]
    for at in (25, 50, 75, 100):
        want.append(int(((DATA["from"] < at) & (DATA["to"] >= at)).sum()))
    texts = [t.get_text() for t in plot.pages[0].axes[0].texts]
    assert texts[texts.index("Number at risk") + 1 :] == list(map(str, want))
    assert "Number at risk" not in words(
        ts.plot.states(DATA, "state", **more, numbers_below=False).pages[0]
    )


def test_a_state_that_is_left_out_still_counts_in_the_100_percent() -> None:
    whole = ts.plot.states(DATA, "state", **SAID, levels={"state": ORDER}).numbers
    plot = ts.plot.states(DATA, "state", **SAID, levels={"state": ORDER[:2]})
    pd.testing.assert_frame_equal(
        plot.numbers, whole[whole["state"].isin(ORDER[:2])].reset_index(drop=True)
    )
    assert any(n.startswith("White area = subjects with another") for n in plot.notes)


def test_days_and_dates_hold_their_last_day() -> None:
    table = pd.DataFrame({"id": [1, 1], "s": ["on", "off"], "a": [1, 8], "b": [7, 10]})
    said = {"start": "a", "end": "b", "id": "id"}
    plot = ts.plot.states(table, "s", **said, time_unit="days")
    assert sorted(set(plot.numbers["time"])) == [0, 7]
    text = "Periods extend from the start of the first day to the end"
    assert text in str(plot.notes)
    day = pd.Timestamp("2023-12-31")
    dated = table.assign(**{k: day + pd.to_timedelta(table[k], "D") for k in "ab"})
    plot = ts.plot.states(dated, "s", **said)
    assert [str(v)[:10] for v in plot.numbers["time"].unique()] == [
        "2024-01-01", "2024-01-08",
    ]  # fmt: skip
    check_readable(plot)


@pytest.mark.parametrize(
    ("table", "more", "said"),
    [
        (DATA, {"end": None}, "name three columns"),
        (DATA, {"id": None}, "name the column with the subject"),
        (DATA.assign(**{"from": 0.0}), {}, "is in two states at 0"),
        (DATA, {"numbers_below": "events"}, "'events' is not known here.*'at risk'"),
        (DATA, {"start": "to", "end": "from"}, "ends before it starts"),
    ],
)
def test_errors_say_what_to_write(table, more, said) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(InputError, match=said):
        ts.plot.states(table, "state", **{**SAID, **more})
