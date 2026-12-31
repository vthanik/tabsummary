"""What a second, independent check of the figures found."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

SCALE = {"id": range(8), "arm": ["A", "B"] * 4, "x": [1.0, 3, 2, 5, 3, 4, 4, 8]}
PEOPLE = pd.DataFrame(SCALE)
VISITS = pd.concat([PEOPLE.assign(hour=h, y=PEOPLE.x + h) for h in (1, 2)])


def entries(plot: Any) -> list[str]:
    return [one.label for part in plot._draft.sections for one in part.entries]


def many(groups: int, times: Any = (1, 4, 12, 24)) -> pd.DataFrame:
    rows = [
        (f"{i:02}", h, 50.0 + i + h / (1 + i)) for i in range(groups) for h in times
    ]
    return pd.DataFrame(rows, columns=["id", "h", "v"])


# ---- the axis of time


def test_many_groups_do_not_stretch_the_axis_of_time() -> None:
    words: dict[str, Any] = {"time": "h", "id": "id", "by": "id"}
    words["x_axis"] = {"min": 0, "max": 24}
    words["stats"] = "mean"
    for groups in (2, 20, 40):
        plot = ts.plot.concentration(many(groups), "v", **words)
        low, high = plot.pages[0].axes[0].get_xlim()
        assert -2 < low <= 0
        assert 24 <= high < 26


def test_points_of_many_groups_stay_near_their_time_and_on_the_axis() -> None:
    data = pd.concat([many(20).assign(id=lambda d, k=k: d.id + k) for k in "ab"])
    data["arm"] = data.id.str[:2]
    plot = ts.plot.concentration(data, "v", scale="linear", time="h", id="id", by="arm")
    ax = plot.pages[0].axes[0]
    low, high = ax.get_xlim()
    places = [x for line in ax.lines for x in line.get_xdata()]
    drawn = [x for x in places if low <= x <= high]
    assert min(drawn) >= low
    assert max(drawn) <= high
    assert len(drawn) == len(places)  # every point is inside
    assert all(min(abs(x - h) for h in (1, 4, 12, 24)) <= 0.46 for x in places)


def test_no_others_in_the_legend_if_there_are_none() -> None:
    change = VISITS.assign(y=VISITS.y - 4)
    words: dict[str, Any] = {"time": "hour", "id": "id", "by": "arm"}
    every = ts.plot.spider(change, "y", highlight=[*range(8)], **words)
    assert "Others" not in entries(every)
    assert "Others" in entries(ts.plot.spider(change, "y", highlight=[1], **words))


# ---- survival


# ---- the N in a legend


def test_an_empty_text_for_n_leaves_no_brackets() -> None:
    words: dict[str, Any] = {"time": "hour", "id": "id", "by": "arm"}
    plot = ts.plot.concentration(VISITS, "y", texts={"N = {n}": ""}, **words)
    assert entries(plot) == ["A", "B"]
    plot = ts.plot.concentration(VISITS, "y", texts={"N = {n}": "n={n}"}, **words)
    assert entries(plot) == ["A (n=4)", "B (n=4)"]


# ---- percents in the four fields


def test_percents_in_the_four_fields() -> None:
    share = {"ALT": [1.0, 4, 5, 1, 1, 1, 1, 1], "BILI": [0.5, 3, 0.5, 3, 1, 1, 1, 1]}
    data = pd.concat(
        [PEOPLE[["id"]].assign(test=t, v=v, up=1.0) for t, v in share.items()]
    )
    words: dict[str, Any] = {
        "test": "test", "liver": "ALT", "bilirubin": "BILI", "upper": "up", "id": "id",
    }  # fmt: skip

    def corners(**more: Any) -> list[str]:
        ax = ts.plot.hys_law(data, "v", **words, **more).pages[0].axes[0]
        return sorted(t.get_text() for t in ax.texts if ": " in t.get_text())

    plain, share_too = corners(), corners(numbers="n (%)")
    assert [one.split(": ")[1] for one in plain] == ["1", "1", "5", "1"]
    assert [one.split(": ")[1] for one in share_too] == [
        "1 (12.5)", "1 (12.5)", "5 (62.5)", "1 (12.5)",
    ]  # fmt: skip
    figure = ts.plot.hys_law(data, "v", numbers="n (%)", **words)
    based = "Percentages are based on the subjects with both tests in the "
    assert based + "plot." in figure.notes
    data["part"] = data.id.map(lambda i: "P" if i < 4 else "Q")
    figure = ts.plot.hys_law(data, "v", numbers="n (%)", panels="part", **words)
    assert based + "panel." in figure.notes
    # A share of the subjects of its own panel
    shown = {t.get_text() for t in figure.pages[0].axes[0].texts}
    assert {"1 (25.0)"} <= shown and "1 (12.5)" not in shown
    with pytest.raises(ts.InputError, match="numbers="):
        corners(numbers="%")
