"""Shift plot: the points are read back and compared with counts in pandas."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from odd import LONG, in_order, made, points, read
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs").query("test.str.startswith('Alanine')")
LABS = LABS.assign(
    first=LABS["id"].map(LABS[LABS["week"] == 0].set_index("id")["value"])
)
LATER = LABS[LABS["week"] > 0]
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)
TAKES = {
    "highest": LATER.groupby("id")["value"].max(),
    "lowest": LATER.groupby("id")["value"].min(),
    "last": LATER.sort_values("day").groupby("id")["value"].last(),
}
FIRST = LABS.groupby("id")["first"].first()


def want(take: str) -> pd.DataFrame:
    return pd.concat([FIRST, TAKES[take]], axis=1).dropna()


@pytest.mark.parametrize("take", TAKES)
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_points_are_start_and_later_value(take: str, engine: str) -> None:
    data = LATER if engine == "pandas" else pl.from_pandas(LATER)
    plot = SUBJECTS.plot.shift(data, "value", start="first", take=take, time="day")
    np.testing.assert_allclose(points(plot.axes), in_order(want(take)))
    numbers = plot.numbers if engine == "pandas" else plot.numbers.to_pandas()
    np.testing.assert_allclose(in_order(numbers[["start", "later"]]), points(plot.axes))
    check_readable(plot)


def test_start_can_be_rows() -> None:
    plot = SUBJECTS.plot.shift(LABS, "value", start={"visit": "Baseline"}, time="week")
    np.testing.assert_allclose(points(plot.axes), in_order(want("highest")))


def test_a_value_before_the_start_is_not_later() -> None:
    data = pd.DataFrame({"id": [1, 1, 1], "day": [-9, 0, 5], "v": [90.0, 20, 30]})
    plot = ts.plot.shift(data, "v", id="id", start={"day": 0}, time="day")
    assert points(plot.axes).tolist() == [[20, 30]]


def test_legend_counts_who_became_high_and_low() -> None:
    plot = SUBJECTS.plot.shift(LATER, "value", start="first", high=40, low=12)
    arm = read("plot_people").set_index("id")["group"]
    seen = words(plot.pages[0])
    pairs = want("highest").join(arm)
    for name in ARMS:
        one = pairs[pairs["group"] == name]
        up, down = one[one["first"] <= 40], one[one["first"] >= 12]
        least = TAKES["lowest"][down.index]
        start = seen.index(name)
        assert seen[start + 1 : start + 4] == [
            str(len(one)),
            f"{(up['value'] > 40).sum()} of {len(up)}",
            f"{(least < 12).sum()} of {len(down)}",
        ]
    lines = [line.get_xdata() for line in plot.axes.lines]
    at = {float(x[0]) for x in lines if len(x) == 2 and x[0] == x[1]}
    assert at == {12, 40}


def test_own_limits_and_multiples() -> None:
    data = LATER.assign(top=np.where(LATER["id"] < "705", 34.0, 43.0))
    plot = SUBJECTS.plot.shift(data, "value", start="first", high="top")
    top = data.groupby("id")["top"].first()
    pairs = want("highest").join(top)
    could = pairs[pairs["first"] <= pairs["top"]]
    seen = [w for w in words(plot.pages[0]) if " of " in w and len(w) < 10]
    assert sum(int(w.split()[0]) for w in seen) == (could["value"] > could["top"]).sum()
    assert sum(int(w.split()[2]) for w in seen) == len(could)
    assert "(34 to 43)" in " ".join(plot.notes)
    many = SUBJECTS.plot.shift(data, "value", start="first", high="top", multiples=True)
    share = pairs[["first", "value"]].div(pairs["top"], axis=0)
    np.testing.assert_allclose(points(many.axes), in_order(share))


def test_both_axes_are_equal() -> None:
    plot = SUBJECTS.plot.shift(LATER, "value", start="first", y_axis="log")
    ax = plot.axes
    assert (
        ax.get_xlim() == ax.get_ylim() and ax.get_xscale() == ax.get_yscale() == "log"
    )
    plot = SUBJECTS.plot.shift(LATER, "value", start="first", x_axis={"max": 60})
    ax = plot.axes
    assert ax.get_xlim() == ax.get_ylim() == (0, 60)
    beyond = int((want("highest") > 60).any(axis=1).sum())
    assert (
        f"Triangles at the edge = {beyond} points outside the axis range." in plot.notes
    )
    clipped = want("highest").clip(upper=60)
    np.testing.assert_allclose(points(ax), in_order(clipped))
    signs = [
        line.get_marker()
        for line in ax.lines
        if line.get_markeredgecolor() == "#1A1A1A"
    ]
    assert len(signs) == beyond and set(signs) <= {"^", ">"}


def test_panels_say_how_many_became_high() -> None:
    data = LATER.assign(
        half=np.where(LATER["week"] <= 8, "Week 2 to 8", "Week 12 to 26")
    )
    plot = SUBJECTS.plot.shift(data, "value", start="first", high=40, panels="half")
    for ax, name in zip(plot.axes, ["Week 2 to 8", "Week 12 to 26"], strict=True):
        one = (
            data[data["half"] == name]
            .groupby("id")
            .agg({"first": "first", "value": "max"})
        )
        one = one.dropna()
        np.testing.assert_allclose(points(ax), in_order(one))
        could = one[one["first"] <= 40]
        head = f"{name}\nBecame high: {(could['value'] > 40).sum()} of {len(could)}"
        assert ax.get_title(loc="left") == head
    check_readable(plot)


def test_note_counts_who_is_missing() -> None:
    people = read("plot_people")
    none = len(people) - LATER["id"].nunique()
    note = SUBJECTS.plot.shift(LATER, "value", start="first").notes[0]
    lost = FIRST[LATER["id"].unique()].isna().sum()
    assert note.startswith(f"{none + lost} of {len(people)} subjects are not shown")


def test_marks_stand_on_the_point() -> None:
    data = made(12).dropna()
    marks = {"Chosen": {"where": {"arm": "Group 1"}, "symbol": "star"}}
    plot = ts.plot.shift(data, "y", start="x", marks=marks)
    chosen = data[data["arm"] == "Group 1"]
    np.testing.assert_allclose(points(plot.axes, "*"), in_order(chosen[["x", "y"]]))


@pytest.mark.parametrize("n", [0, 1, 2, 500])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_of_subjects(n: int, groups: int) -> None:
    data = made(n, groups)
    more = {"by": "arm"} if n else {}
    plot = ts.plot.shift(data, "y", id="id", start="x", high=40, low=5, **more)
    check_readable(plot)
    np.testing.assert_allclose(points(plot.axes), in_order(data[["x", "y"]].dropna()))


def test_long_names() -> None:
    data = made(40).assign(arm=lambda d: d["arm"] + " " + LONG)
    for more in ({"by": "arm"}, {"panels": "arm"}):
        labels = {"y": LONG}
        check_readable(
            ts.plot.shift(data, "y", start="x", high=40, labels=labels, **more)
        )


def test_errors_say_what_to_write() -> None:
    data = made(6)
    with pytest.raises(InputError, match="start= is the column"):
        ts.plot.shift(data, "y")
    with pytest.raises(InputError, match='take="last" needs time='):
        ts.plot.shift(data, "y", start="x", take="last")
    with pytest.raises(InputError, match="needs high="):
        ts.plot.shift(data, "y", start="x", multiples=True)
    two = pd.DataFrame({"id": [1, 1], "x": [1, 2], "y": [3, 4]})
    with pytest.raises(InputError, match="more than one value at the start: 1 and 2"):
        ts.plot.shift(two, "y", id="id", start="x")
    with pytest.raises(InputError, match="log axis has no place"):
        ts.plot.shift(data.assign(x=0), "y", start="x", x_axis="log")
    with pytest.raises(InputError, match="total= has no meaning"):
        ts.plot.shift(data, "y", start="x", total=True)


@pytest.mark.parametrize("name", ["shift", "scatter", "ecdf", "bland_altman"])
def test_labels_of_the_call_win_over_the_subject_data(name: str) -> None:
    people = ts.subject_data(
        read("plot_people"), id="id", by="group", labels={"group": "Old name"}
    )
    data = LABS[LABS["week"] == 2]
    ask = {
        "shift": (("value",), {"start": "first", "high": 40}),
        "scatter": (("first", "value"), {}),
        "bland_altman": (("first", "value"), {}),
    }.get(name, (("value",), {}))
    marks = {} if name == "ecdf" else {
        "marks": {"A": {"where": {"id": ["701-1015"]}}}
    }  # fmt: skip
    make = getattr(people.plot, name)
    for labels, want in ((None, "Old name"), ({"group": "Arm"}, "Arm")):
        plot = make(data, *ask[0], labels=labels, **ask[1], **marks)
        assert want in words(plot.figure)


def test_the_legend_of_panels_counts_subjects() -> None:
    twice = pd.concat([LATER.assign(half="One"), LATER.assign(half="Two")])
    plot = SUBJECTS.plot.shift(twice, "value", start="first", panels="half")
    people = read("plot_people").set_index("id")["group"]
    counts = want("highest").index.map(people).value_counts()
    assert [w for w in words(plot.figure) if "(n = " in w] == [
        f"{arm} (n = {counts[arm]})" for arm in ARMS
    ]


def test_a_log_axis_ends_near_the_data() -> None:
    data = pd.DataFrame({"id": [1, 2, 3], "first": [6, 40, 90], "later": [11, 7, 129]})
    log = {"scale": "log"}
    ask = {"id": "id", "start": "first"}
    ax = ts.plot.shift(data, "later", y_axis="log", **ask).axes
    assert ax.get_xlim() == ax.get_ylim() == pytest.approx((5, 200))
    assert ax.get_xticks().tolist() == [5, 10, 20, 50, 100, 200]
    ax = ts.plot.shift(data, "later", y_axis={**log, "min": 1}, **ask).axes
    assert ax.get_ylim() == pytest.approx((1, 200))
    ax = ts.plot.shift(data, "later", y_axis={**log, "base": 2}, **ask).axes
    assert ax.get_ylim() == pytest.approx((4, 256))


PHUSE = pd.DataFrame(
    {"id": [1, 1, 2, 2, 3, 3], "arm": "A", "value": [1.9, 9.5, 5, 6, 1, 5], "base": 5.0}
)


@pytest.mark.parametrize(
    ("take", "low", "high"),
    [("lowest", "2 of 3", "1 of 3"), ("highest", "2 of 3", "1 of 3"),
     ("last", "0 of 3", "1 of 3")],
)  # fmt: skip
def test_each_side_is_counted_on_its_own_value(take: str, low: str, high: str) -> None:
    """The highest value counts for high, also if the lowest is drawn."""
    data = PHUSE.assign(day=[1, 2] * 3)
    said = {"id": "id", "by": "arm", "start": "base", "take": take, "time": "day",
            "low": 2, "high": 9}  # fmt: skip
    one = ts.plot.shift(data, "value", **said)
    text = " ".join(words(one.pages[0]))
    assert low in text and high in text
    row = one.numbers.set_index("subject").loc["1"]
    assert (row["lowest"], row["highest"]) == (1.9, 9.5)
    two = pd.concat([data, data.assign(arm="B", id=data["id"] + 3)])
    many = ts.plot.shift(two, "value", **said, panels="arm")
    for ax in many.axes:
        head = ax.get_title(loc="left")
        assert f"Became low: {low}" in head and f"Became high: {high}" in head


def _slanted(ax) -> list[float]:
    """The change of each line that runs parallel to the diagonal."""
    out = []
    for line in ax.lines:
        x, y = (np.asarray(v, float) for v in line.get_data())
        if len(x) > 1 and np.ptp(x) > 0 and np.ptp(y) > 0:
            np.testing.assert_allclose(y - x, (y - x)[0])
            out.append(round(float((y - x)[0]), 6))
    return sorted(out)


@pytest.mark.parametrize("scale", ["linear", "log"])
def test_lines_parallel_to_the_diagonal(scale: str) -> None:
    said = {"start": "first", "y_axis": scale}
    lines = {0: "", 20: "+20", -10: "-10"}
    plot = SUBJECTS.plot.shift(LATER, "value", **said, diagonal=lines)
    assert _slanted(plot.axes) == [-10, 0, 20]
    seen = words(plot.pages[0])
    assert "+20" in seen and "\N{MINUS SIGN}10" in seen
    text = " ".join(plot.notes)
    assert "Solid line = no change. Dotted lines = change by" in text
    check_readable(plot)
    assert _slanted(SUBJECTS.plot.shift(LATER, "value", **said).axes) == [0]
    bare = SUBJECTS.plot.shift(LATER, "value", **said, diagonal=False)
    assert _slanted(bare.axes) == []
    assert "no change" not in " ".join(bare.notes)
    with pytest.raises(InputError, match="diagonal=: a change of 900"):
        SUBJECTS.plot.shift(LATER, "value", **said, diagonal=900)


def test_words_at_the_limits() -> None:
    data = LATER.assign(top=np.where(LATER["id"] < "705", 34.0, 43.0))
    plain = SUBJECTS.plot.shift(data, "value", start="first", low=12, high="top")
    said = {"start": "first", "low": {12: "LLN"}, "high": {"top": "ULN"}}
    plot = SUBJECTS.plot.shift(data, "value", **said)
    assert words(plot.pages[0]).count("LLN") == words(plot.pages[0]).count("ULN") == 2
    pd.testing.assert_frame_equal(plot.numbers, plain.numbers)
    assert plot.notes == plain.notes
    check_readable(plot)
    check_readable(SUBJECTS.plot.shift(data, "value", **said, panels="group"))
    with pytest.raises(InputError, match="high=: write one limit"):
        SUBJECTS.plot.shift(data, "value", start="first", high={40: "a", 50: "b"})
