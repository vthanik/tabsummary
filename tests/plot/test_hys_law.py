"""Liver safety plot: points and corner counts against a count in pandas."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from odd import LONG, in_order, points
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

ASK = {"id": "id", "test": "test", "liver": ["ALT", "AST"], "bilirubin": "BILI"}


def labs(n: int, groups: int = 2, seed: int = 4) -> pd.DataFrame:
    """Made-up liver values: three visits, limits that differ between subjects."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        ill, top = rng.lognormal(0.2, 0.7), 34 + 9 * (i % 2)
        for day in (14, 60, 120):
            for test, limit in (("ALT", top), ("AST", 36), ("BILI", 21)):
                strong = ill if test != "BILI" else ill**0.6
                value = np.round(limit * strong * rng.lognormal(-0.3, 0.5), 1)
                rows.append((i, f"Group {i % groups + 1}", test, day, value, limit))
        rows.append((i, f"Group {i % groups + 1}", "Other", 14, -5.0, 0))
    names = ["id", "arm", "test", "day", "value", "top"]
    return pd.DataFrame(rows, columns=names)


def counted(data: pd.DataFrame, within: float | None) -> pd.DataFrame:
    """The slow way: every liver value of a subject against every bilirubin."""
    data = data.assign(x=data["value"] / data["top"].replace(0, np.nan))
    liver = data[data["test"].isin(["ALT", "AST"])]
    bili = data[data["test"] == "BILI"]
    both = liver.merge(bili, on="id", suffixes=("_l", "_b"))
    both = both[(both["x_l"] >= 3) & (both["x_b"] > 2)]
    if within is not None:
        both = both[(both["day_l"] - both["day_b"]).abs() <= within]
    out = pd.DataFrame(
        {"liver": liver.groupby("id")["x"].max(), "bili": bili.groupby("id")["x"].max()}
    )
    return out.assign(possible=out.index.isin(both["id"]))


@pytest.mark.parametrize("within", [None, 30, 60])
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_points_and_counts(within: float | None, engine: str) -> None:
    data = labs(200)
    want = counted(data, within)
    more = {} if within is None else {"time": "day", "within_days": within}
    table = data if engine == "pandas" else pl.from_pandas(data)
    plot = ts.plot.hys_law(table, "value", upper="top", by="arm", **ASK, **more)
    np.testing.assert_allclose(points(plot.axes), in_order(want[["liver", "bili"]]))
    assert plot.numbers["possible"].sum() == want["possible"].sum()
    high, yellow = want["liver"] >= 3, want["bili"] > 2
    late = int((high & yellow & ~want["possible"]).sum())
    assert (late > 0) == (within is not None)
    seen = words(plot.figure)
    many = f"{want['possible'].sum()}" + (f" (+{late})" if late else "")
    assert f"Possible Hy's law: {many}" in seen
    assert f"High bilirubin only: {(yellow & ~high).sum()}" in seen
    assert f"High ALT or AST only: {(high & ~yellow).sum()}" in seen
    assert f"Neither high: {(~high & ~yellow).sum()}" in seen
    assert len(points(plot.axes, "x")) == late
    arm = data.groupby("id")["arm"].first()
    for name in ("Group 1", "Group 2"):
        at = seen.index(name)
        one = want[arm == name]
        assert seen[at + 1 : at + 3] == [str(len(one)), str(one["possible"].sum())]
    check_readable(plot)


def test_the_limits_themselves() -> None:
    """3 times ALT is high, 2 times bilirubin is not, also after a division."""
    data = pd.DataFrame(
        {
            "id": [1, 1, 2, 2, 3, 3],
            "test": ["ALT", "BILI"] * 3,
            "value": [0.3, 2.1, 2.9, 2.1, 3, 2],
            "top": [0.1, 1, 1, 1, 1, 1],
        }
    )
    ask = {**ASK, "liver": "ALT"}
    plot = ts.plot.hys_law(data, "value", upper="top", **ask)
    assert plot.numbers["possible"].to_list() == [True, False, False]
    plot = ts.plot.hys_law(data, "value", upper="top", limits=(2, 1.5), **ask)
    assert plot.numbers["possible"].to_list() == [True, True, True]
    assert "at least 2 times and total bilirubin more than 1.5" in " ".join(plot.notes)


def test_days_apart() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 1, 1, 2, 2],
            "test": ["ALT", "BILI", "ALT", "ALT", "BILI"],
            "value": [5, 3, 9, 5, 3],
            "day": [10, 40, 90, 10, 41],
        }
    )
    ask = {**ASK, "liver": "ALT", "upper": 1, "time": "day"}
    plot = ts.plot.hys_law(data, "value", **ask)
    # The highest ALT is 50 days away, but another high one is 30 days away.
    assert plot.numbers["possible"].to_list() == [True, False]
    assert points(plot.axes).tolist() == [[5, 3], [9, 3]]
    assert (
        "1 with both values high, but not within 30 days of "
        "each other." in " ".join(plot.notes)
    )
    data.loc[1, "day"] = np.nan
    plot = ts.plot.hys_law(data, "value", **ask)
    assert not plot.numbers["possible"].any()
    assert "1 subject with both values high but missing days." in plot.notes[0]


def test_panels_count_their_own() -> None:
    data = labs(120, 3)
    want = counted(data, None)
    arm = data.groupby("id")["arm"].first()
    plot = ts.plot.hys_law(data, "value", upper="top", panels="arm", **ASK)
    for ax, name in zip(plot.axes, sorted(arm.unique()), strict=True):
        one = want[arm == name]
        np.testing.assert_allclose(points(ax), in_order(one[["liver", "bili"]]))
        high, yellow = one["liver"] >= 3, one["bili"] > 2
        corners = [t.get_text() for t in ax.texts]
        assert corners == [
            str(v.sum())
            for v in (yellow & ~high, one["possible"], ~high & ~yellow, high & ~yellow)
        ]
    check_readable(plot)


def test_note_counts_who_is_missing() -> None:
    data = labs(20)
    data = data[~((data["id"] == 3) & (data["test"] == "BILI"))]
    data = data[~((data["id"] < 2) & data["test"].isin(["ALT", "AST"]))]
    data = data[data["id"] != 9]
    people = pd.DataFrame({"id": range(20)})
    plot = ts.plot.hys_law(data, "value", upper="top", out_of=people, **ASK)
    assert plot.notes[0] == (
        "4 of 20 subjects are not shown: 1 with no row in the data, "
        "2 with no liver value, 1 with no bilirubin value."
    )


@pytest.mark.parametrize("n", [1, 2, 500])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_of_subjects(n: int, groups: int) -> None:
    data = labs(n, groups)
    plot = ts.plot.hys_law(
        data, "value", upper="top", by="arm", x_axis={"max": 5}, **ASK
    )
    check_readable(plot)
    assert len(points(plot.axes)) == n


def test_no_rows_and_long_names() -> None:
    data = labs(30)
    with pytest.warns(SummaryWarning, match="It holds nothing"):
        check_readable(ts.plot.hys_law(data[:0], "value", upper="top", **ASK))
    data["arm"] += " " + LONG
    for more in ({"by": "arm"}, {"panels": "arm"}):
        check_readable(ts.plot.hys_law(data, "value", upper="top", **ASK, **more))


def test_marks_stand_on_the_point() -> None:
    data = labs(12)
    marks = {"Chosen": {"where": {"id": [4]}, "symbol": "star"}}
    plot = ts.plot.hys_law(data, "value", upper="top", marks=marks, **ASK)
    want = counted(data, None).loc[[4], ["liver", "bili"]]
    np.testing.assert_allclose(points(plot.axes, "*"), want)


def test_errors_say_what_to_write() -> None:
    data = labs(4)
    with pytest.raises(InputError, match="name the column with the subject"):
        ts.plot.hys_law(data, "value", upper="top", **{**ASK, "id": None})
    with pytest.raises(InputError, match="names a test that is in liver= too"):
        ts.plot.hys_law(data, "value", upper="top", **{**ASK, "bilirubin": "ALT"})
    with pytest.raises(InputError, match="an upper limit is 0 or less"):
        ts.plot.hys_law(data.assign(top=0), "value", upper="top", **ASK)
    with pytest.raises(InputError, match="write two multiples"):
        ts.plot.hys_law(data, "value", upper="top", limits=3, **ASK)
    with pytest.raises(InputError, match="a value is below 0"):
        ts.plot.hys_law(data.assign(value=-1), "value", upper="top", **ASK)
    with pytest.raises(InputError, match="log axis has no place"):
        ts.plot.hys_law(data.assign(value=0), "value", upper="top", **ASK)


def test_a_name_that_is_no_test_stops_with_the_names_that_are() -> None:
    data = labs(4)
    with pytest.raises(
        InputError, match=r"bilirubin=: test never holds 'XY'\. It holds: 'ALT'"
    ):
        ts.plot.hys_law(data, "value", upper="top", **{**ASK, "bilirubin": "XY"})
    with pytest.raises(InputError, match="liver=: test never holds 'ALAT'"):
        ts.plot.hys_law(data, "value", upper="top", **{**ASK, "liver": "ALAT"})
    # One of two liver tests is enough, and the message says which one is not there.
    with pytest.warns(SummaryWarning, match="never holds 'GLDH'"):
        ts.plot.hys_law(data, "value", upper="top", **{**ASK, "liver": ["ALT", "GLDH"]})


# ---- names of the corners, other tests than ALT, and marks


def _draw(data=None, **more):
    said = {"upper": "top", "by": "arm", **ASK, **more}
    return ts.plot.hys_law(labs(120) if data is None else data, "value", **said)


def _all(**more):
    return [t.strip() for t in words(_draw(**more).pages[0])]


def test_own_names_of_the_corners():
    plain = _all()
    both = next(t for t in plain if t.startswith("Possible Hy's law:"))
    number = both.removeprefix("Possible Hy's law")
    shown = _all(texts={"Possible Hy's law": "Potential case", "Neither high": ""})
    assert f"Potential case{number}" in shown
    assert not any("Possible Hy's law" in t for t in shown)
    # An empty name takes the number with it.
    assert not any(t.startswith((":", "Neither high")) for t in shown)
    # The whole text still works, as it is printed.
    assert "Two cases" in _all(texts={both: "Two cases"})


def test_hys_law_is_about_alt_and_ast():
    table = labs(120)
    table["test"] = table["test"].replace({"ALT": "ALP"})
    plot = _draw(table, liver="ALP")
    shown = words(plot.pages[0])
    assert any(t.startswith("Both high: ") for t in shown) and "Both high" in shown
    every = " ".join([*shown, *plot.notes, plot.alt])
    assert "Hy's" not in every and "Both high = ALP at least 3 times" in every


def test_marks_around_the_possible_cases():
    name = "Within 30 days"
    plot = _draw(marks={name: {"possible": True, "color": "red"}})
    rows = plot.numbers[plot.numbers["possible"]]
    rings = [
        (v.get_xdata()[0], v.get_ydata()[0])
        for v in plot.pages[0].axes[0].lines
        if v.get_markeredgecolor() == "red"
    ]
    assert sorted(rings) == sorted(zip(rows["liver"], rows["bilirubin"], strict=True))
    assert rings and f"{name} ({len(rings)})" in words(plot.pages[0])
    check_readable(plot)
    with pytest.raises(InputError, match="'possible' is not known"):
        table = labs(9).drop_duplicates("id")
        said = {name: {"possible": 1}}
        ts.plot.shift(table, "value", start="top", id="id", marks=said)


def test_a_time_window_needs_the_day() -> None:
    data = labs(20)
    said = {"value": "value", "upper": "top", **ASK}
    with pytest.raises(InputError, match="within_days= needs time="):
        ts.plot.hys_law(data, **said, within_days=30)
    plot = ts.plot.hys_law(data, **said, time="day")
    assert any("within 30 days" in n for n in plot.notes)
