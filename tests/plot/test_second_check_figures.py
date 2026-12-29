"""What a second, independent check of the figures found."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import pandas as pd
import pytest
from matplotlib.colors import to_hex
from reading import drawn as drawing

import tabular_summary as ts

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


@pytest.mark.parametrize("name", ["concentration", "means", "lines"])
def test_many_groups_do_not_stretch_the_axis_of_time(name: str) -> None:
    words: dict[str, Any] = {"time": "h", "id": "id", "by": "id"}
    words["x_axis"] = {"min": 0, "max": 24}
    if name != "lines":
        words["stats"] = "mean"
    draw = getattr(ts.plot, name)
    for groups in (2, 20, 40):
        low, high = draw(many(groups), "v", **words).pages[0].axes[0].get_xlim()
        assert -2 < low <= 0
        assert 24 <= high < 26


def test_points_of_many_groups_stay_near_their_time_and_on_the_axis() -> None:
    data = pd.concat([many(20).assign(id=lambda d, k=k: d.id + k) for k in "ab"])
    data["arm"] = data.id.str[:2]
    plot = ts.plot.means(data, "v", time="h", id="id", by="arm")
    ax = plot.pages[0].axes[0]
    low, high = ax.get_xlim()
    places = [x for line in ax.lines for x in line.get_xdata()]
    drawn = [x for x in places if low <= x <= high]
    assert min(drawn) >= low
    assert max(drawn) <= high
    assert len(drawn) == len(places)  # every point is inside
    assert all(min(abs(x - h) for h in (1, 4, 12, 24)) <= 0.46 for x in places)


# ---- names at the ends of the lines

ENDS = (5.0, 5.02, 5.04, 5.06, 4.9, 4.88, 4.0, 2.0)


def close_lines(**more: Any) -> Any:
    rows = [
        (k, t, v)
        for k, end in zip("ABCDEFGH", ENDS, strict=True)
        for t, v in ((1, 1.0), (2, end))
    ]
    data = pd.DataFrame(rows, columns=["id", "t", "v"])
    more = {"highlight": list("ABCDEFGH"), **more}
    return ts.plot.lines(data, "v", time="t", id="id", **more)


def test_a_name_beside_another_line_points_at_its_own() -> None:
    plot = close_lines()
    page = plot.pages[0]
    drawing(page)
    texts = {t.get_text(): t for t in page.axes[0].texts}
    moved = {k: t.xyann[1] for k, t in texts.items() if len(k) == 1}
    # As many go up as down: the farthest stood 41 points away, now it is 24
    assert max(map(abs, moved.values())) < 30
    assert abs(moved["H"]) < 0.01
    for name, away in moved.items():
        assert texts[name].arrow_patch.get_visible() == (abs(away) > 2)
    # Lowest line, lowest name
    order = sorted("ABCDEF", key=lambda k: ENDS["ABCDEFGH".index(k)])
    height = page.axes[0].transData.transform
    at = [
        height((2, ENDS["ABCDEFGH".index(k)]))[1] * 72 / page.figure.dpi + moved[k]
        for k in order
    ]
    assert all(b - a >= 9 for a, b in pairwise(at))


def test_a_name_has_the_color_of_its_line() -> None:
    plot = close_lines(highlight=["A", "G"])
    tips = plot._draft.tips
    ax = plot.pages[0].axes[0]
    lines = {tips[x.get_gid()]: x for x in ax.lines if x.get_gid() in tips}
    for text in (t for t in ax.texts if t.get_text() in ("A", "G")):
        assert to_hex(text.get_color()) == to_hex(lines[text.get_text()].get_color())
    assert "Others" in entries(plot)


def test_no_others_in_the_legend_if_there_are_none() -> None:
    assert "Others" not in entries(close_lines())
    change = VISITS.assign(y=VISITS.y - 4)
    words: dict[str, Any] = {"time": "hour", "id": "id", "by": "arm"}
    every = ts.plot.spider(change, "y", highlight=[*range(8)], **words)
    assert "Others" not in entries(every)
    assert "Others" in entries(ts.plot.spider(change, "y", highlight=[1], **words))


# ---- a forest plot of a comparison


def test_the_rows_of_a_forest_plot_are_named_as_in_the_table() -> None:
    table = ts.over_time(
        VISITS, "y", id="id", by="arm", time="hour", labels={"hour": "Time (h)"}
    )
    plot = table.stats("mean").compare("A").plot()
    assert plot.numbers["label"].tolist() == ["1", "2"]
    assert "Time (h)" in [t.get_text() for t in plot.figure.axes[0].texts]

    both = pd.concat([VISITS.assign(test=t) for t in ("K, serum", "Na")])
    table = ts.over_time(
        both, "y", id="id", by="arm", time="hour", within={"test": "Test"}
    )
    plot = table.stats("mean").compare("A").plot()
    want = ["K, serum, 1", "K, serum, 2", "Na, 1", "Na, 2"]
    assert plot.numbers["label"].tolist() == want
    assert "Test, hour" in [t.get_text() for t in plot.figure.axes[0].texts]


# ---- survival


def test_no_interval_in_the_note_if_the_legend_has_no_room_for_it() -> None:
    data = pd.DataFrame({"id": range(60), "arm": list("AB") * 30})
    data["part"] = [f"P{i // 10}" for i in range(60)]
    data["day"], data["event"] = [i % 10 + 1.0 for i in range(60)], [1, 1, 0] * 20
    words: dict[str, Any] = {"id": "id", "time": "day", "event": {"event": 1}}
    six = ts.plot.survival(data, by="arm", panels="part", **words)
    assert six.notes == ("Kaplan-Meier estimates.",)
    one = ts.plot.survival(data, by="arm", **words)
    assert one.notes[0].startswith("Kaplan-Meier estimates with 95% CI")


# ---- the N in a legend


def test_an_empty_text_for_n_leaves_no_brackets() -> None:
    words: dict[str, Any] = {"time": "hour", "id": "id", "by": "arm"}
    plot = ts.plot.lines(VISITS, "y", texts={"N = {n}": ""}, **words)
    assert entries(plot) == ["A", "B"]
    plot = ts.plot.lines(VISITS, "y", texts={"N = {n}": "n={n}"}, **words)
    assert entries(plot) == ["A (n=4)", "B (n=4)"]


# ---- lines on both scales


def test_lines_on_a_linear_and_a_log_axis_side_by_side() -> None:
    data = VISITS.copy()
    data.loc[(data.id == 0) & (data.hour == 2), "y"] = 0.0
    words: dict[str, Any] = {"time": "hour", "id": "id", "by": "arm"}
    plot = ts.plot.lines(data, "y", scale="both", **words)
    left, right = plot.pages[0].axes
    assert (left.get_yscale(), right.get_yscale()) == ("linear", "log")
    assert plot.numbers.groupby("axis").size().to_dict() == {"linear": 16, "log": 15}
    assert "Not shown: 1 value of 0 or below (log axis)." in plot.notes
    # Subject 0 has one value left on the log axis, and two on the other
    assert "1 line has only one value, shown as a point." in plot.notes
    alone = ts.plot.lines(data, "y", scale="log", **words)
    assert alone.pages[0].axes[0].get_yscale() == "log"
    assert "axis" not in ts.plot.lines(data, "y", **words).numbers


def test_mistakes_with_the_scale_of_lines() -> None:
    words: dict[str, Any] = {"time": "hour", "id": "id", "by": "arm"}
    with pytest.raises(ts.InputError, match="panels=: two axes for each"):
        ts.plot.lines(VISITS, "y", scale="both", panels="arm", **words)
    with pytest.raises(ts.InputError, match="scale="):
        ts.plot.lines(VISITS, "y", scale="both", y_axis={"scale": "log"}, **words)
    with pytest.raises(ts.InputError, match="scale="):
        ts.plot.lines(VISITS, "y", scale="logs", **words)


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
