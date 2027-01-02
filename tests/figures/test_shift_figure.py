"""Shift figure: points and counts against a count in pandas."""

from __future__ import annotations

from pathlib import Path

import looking
import numpy as np
import pandas as pd
import polars as pl
import pytest

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation" / "data"
ARMS = ["Placebo", "Low dose", "High dose"]
PEOPLE = pd.read_csv(ROOT / "plot_people.csv")
LABS = pd.read_csv(ROOT / "plot_labs.csv").query("test.str.startswith('Alanine')")
LABS = LABS.assign(
    first=LABS["id"].map(LABS[LABS["week"] == 0].set_index("id")["value"])
)
LATER = LABS[LABS["week"] > 0]
OWN = LATER.assign(top=np.where(LATER["id"] < "705", 34.0, 43.0))
SUBJECTS = ts.subject_data(PEOPLE, id="id", by="group", levels={"group": ARMS})
TAKES = {
    "highest": LATER.groupby("id")["value"].max(),
    "lowest": LATER.groupby("id")["value"].min(),
    "last": LATER.sort_values("day").groupby("id")["value"].last(),
}
FIRST = LABS.groupby("id")["first"].first()


def texts(plot) -> list[str]:
    return looking.texts(plot._layout_of())


def faults(plot) -> list[str]:
    return looking.faults(plot._layout_of())


def want(take: str) -> pd.DataFrame:
    return pd.concat([FIRST, TAKES[take]], axis=1).dropna()


def drawn(plot, panel: int = 0) -> np.ndarray:
    """The places of all symbols, each once."""
    some = [m for m in plot._layout_of().plots[panel].marks if m.part == "points"]
    x, y = (np.concatenate([getattr(m, k) for m in some] or [[]]) for k in "xy")
    return np.unique(np.column_stack([x, y]), axis=0)


def slanted(plot) -> list[float]:
    """The change of each line."""
    marks = plot._layout_of().plots[0].marks
    out = [m.y - m.x for m in marks if m.part == "reflines"]
    assert all(np.allclose(v[np.isfinite(v)], v[-1]) for v in out)
    return sorted(round(float(v[-1]), 6) for v in out)


def found(plot, word: str) -> float:
    table = plot.results
    return float(table[table["statistic"] == word]["value"].sum())


@pytest.mark.parametrize("take", TAKES)
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_points_are_start_and_later_value(take: str, engine: str) -> None:
    data = LATER if engine == "pandas" else pl.from_pandas(LATER)
    plot = SUBJECTS.plot.shift(
        data, "value", baseline="first", per_subject=take, time="day"
    )
    np.testing.assert_allclose(drawn(plot), np.unique(want(take), axis=0))
    numbers = plot.numbers if engine == "pandas" else plot.numbers.to_pandas()
    got = numbers.set_index("subject")[["baseline", "later"]].sort_index()
    np.testing.assert_allclose(got, want(take).sort_index())
    assert not faults(plot)


def test_start_can_be_rows() -> None:
    plot = SUBJECTS.plot.shift(
        LABS, "value", baseline={"visit": "Baseline"}, time="week"
    )
    np.testing.assert_allclose(drawn(plot), np.unique(want("highest"), axis=0))
    data = pd.DataFrame({"id": [1, 1, 1], "day": [-9, 0, 5], "v": [90.0, 20, 30]})
    plot = ts.plot.shift(data, "v", id="id", baseline={"day": 0}, time="day")
    assert drawn(plot).tolist() == [[20, 30]]


def test_who_became_high_and_low() -> None:
    plot = SUBJECTS.plot.shift(LATER, "value", baseline="first", uln=40, lln=12)
    pairs = want("highest").join(PEOPLE.set_index("id")["group"])
    seen = texts(plot)
    for name in ARMS:
        one = pairs[pairs["group"] == name]
        up, down = one[one["first"] <= 40], one[one["first"] >= 12]
        least = TAKES["lowest"][down.index]
        assert f"{(up['value'] > 40).sum()} of {len(up)}" in seen
        assert f"{(least < 12).sum()} of {len(down)}" in seen
    ats = {r.at for r in plot._spec.refs}
    assert ats == {(12,), (40,)}


def test_own_limits_and_multiples() -> None:
    plot = SUBJECTS.plot.shift(OWN, "value", baseline="first", uln="top")
    pairs = want("highest").join(OWN.groupby("id")["top"].first())
    could = pairs[pairs["first"] <= pairs["top"]]
    assert found(plot, "high") == (could["value"] > could["top"]).sum()
    assert found(plot, "high of") == len(could)
    assert "Shaded = upper limit of normal (34 to 43)." in " ".join(plot.notes)
    hidden = plot.shading(visible=False)
    assert "Shaded" not in " ".join(hidden.notes)
    many = SUBJECTS.plot.shift(
        OWN, "value", baseline="first", uln="top", multiples=True
    )
    share = pairs[["first", "value"]].div(pairs["top"], axis=0)
    np.testing.assert_allclose(drawn(many), np.unique(share, axis=0))
    assert found(many, "high") == found(plot, "high")


def test_what_is_said_about_one_axis_holds_for_both() -> None:
    plot = SUBJECTS.plot.shift(LATER, "value", baseline="first")
    for one in (plot, plot.y_axis(scale="log"), plot.x_axis(limits=(0, 60))):
        page = one._layout_of().plots[0]
        x, y = page.x.scale, page.y.scale
        assert (x.low, x.high, x.log) == (y.low, y.high, y.log)
        assert page.wide == pytest.approx(page.high)
    beyond = len(np.unique(want("highest")[(want("highest") > 60).any(axis=1)], axis=0))
    note = f"Outside the range of the axes: {beyond} symbols."
    assert note in plot.x_axis(limits=(0, 60)).notes


def test_panels_count_their_own() -> None:
    halves = ["Week 2 to 8", "Week 12 to 26"]
    data = LATER.assign(half=np.where(LATER["week"] <= 8, *halves))
    plot = ts.plot.shift(
        data, "value", id="id", baseline="first", uln=40, panels="half"
    )
    results = plot.results
    for i, name in enumerate(halves):
        one = data[data["half"] == name].groupby("id")
        one = one.agg({"first": "first", "value": "max"}).dropna()
        np.testing.assert_allclose(drawn(plot, i), np.unique(one, axis=0))
        could = one[one["first"] <= 40]
        own = results[results["panel"] == name].set_index("statistic")["value"]
        assert own["high"] == (could["value"] > 40).sum() and own["n"] == len(one)
        assert f"{own['high']:.0f} of {len(could)}" in texts(plot)
    assert not faults(plot)


def test_note_counts_who_is_missing() -> None:
    none = len(PEOPLE) - LATER["id"].nunique()
    note = SUBJECTS.plot.shift(LATER, "value", baseline="first").notes[0]
    lost = FIRST[LATER["id"].unique()].isna().sum()
    assert note.startswith(f"{none + lost} of {len(PEOPLE)} subjects are not shown")


PHUSE = pd.DataFrame(
    {"id": [1, 1, 2, 2, 3, 3], "value": [1.9, 9.5, 5, 6, 1, 5], "base": 5.0,
     "day": [1, 2] * 3}
)  # fmt: skip


@pytest.mark.parametrize(
    ("take", "low", "high"), [("lowest", 2, 1), ("highest", 2, 1), ("last", 0, 1)]
)
def test_each_side_is_counted_on_its_own_value(take: str, low: int, high: int) -> None:
    """The highest value counts for high, also if the lowest is drawn."""
    plot = ts.plot.shift(
        PHUSE,
        "value",
        id="id",
        baseline="base",
        per_subject=take,
        time="day",
        lln=2,
        uln=9,
    )
    assert (found(plot, "low"), found(plot, "high")) == (low, high)
    row = plot.numbers.set_index("subject").loc["1"]
    assert (row["lowest"], row["highest"]) == (1.9, 9.5)


@pytest.mark.parametrize("scale", ["linear", "log"])
def test_lines_at_the_same_change(scale: str) -> None:
    said = {"baseline": "first", "changes": [20, -10]}
    plot = SUBJECTS.plot.shift(LATER, "value", **said).x_axis(scale=scale)
    assert slanted(plot) == [-10, 0, 20]
    note = "Thin line = no change. Dotted lines = change by \N{MINUS SIGN}10 and 20."
    assert note in " ".join(plot.notes)
    bare = plot.reflines(visible=False)
    assert slanted(bare) == [] and "no change" not in " ".join(bare.notes)
    with pytest.raises(InputError, match="changes=: a change of 900"):
        SUBJECTS.plot.shift(LATER, "value", baseline="first", changes=900)


def test_several_subjects_at_one_place() -> None:
    data = pd.DataFrame({"id": range(5), "a": [1, 1, 1, 2, 3], "b": [4, 4, 4, 5, 6]})
    plot = ts.plot.shift(data, "b", id="id", baseline="a")
    assert len(drawn(plot)) == 3 and len(plot.numbers) == 5
    assert "Larger symbols = up to 3 points at the same position." in " ".join(
        plot.notes
    )


def test_a_value_of_0_is_an_arrow_on_a_log_axis() -> None:
    data = pd.DataFrame({"id": range(4), "a": [0.0, 2, 0, 5], "b": [3.0, 0, 0, 9]})
    plot = ts.plot.shift(data, "b", id="id", baseline="a")
    assert "Arrow" not in " ".join(plot.notes)
    plot = plot.x_axis(scale="log")
    assert "has no place on a log axis (3)." in " ".join(plot.notes)
    assert not faults(plot)


@pytest.mark.parametrize("n", [0, 1, 2, 500])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_and_long_names(n: int, groups: int) -> None:
    rng = np.random.default_rng(1)
    arm = [f"Group {i % groups + 1} with a very long name" for i in range(n)]
    x = np.round(rng.lognormal(3.2, 0.4, n), 1)
    data = pd.DataFrame({"id": range(n), "arm": arm, "x": x, "y": x[::-1]})
    more = {"by": "arm"} if n else {}
    plot = ts.plot.shift(data, "y", id="id", baseline="x", uln=40, lln=5, **more)
    assert len(plot.numbers) == n and (n or "No values" in texts(plot))
    assert not faults(plot)


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({"baseline": None}, "baseline= is the variable"),
        ({"per_subject": "last"}, 'per_subject="last" needs time='),
        ({"per_subject": "first"}, "per_subject"),
        ({"multiples": True}, "needs uln="),
        ({"uln": True}, "uln=: write a variable or a number"),
        ({"changes": 0}, "changes=: write a number other than 0"),
        ({}, "more than one baseline value: 1 and 2"),
    ],
)
def test_errors_say_what_to_write(more: dict, message: str) -> None:
    two = pd.DataFrame({"id": [1, 1], "x": [1, 2], "y": [3, 4]})
    with pytest.raises(InputError, match=message):
        ts.plot.shift(two, "y", id="id", **{"baseline": "x", **more})


def test_the_numbers_hold_both_limits_also_as_multiples() -> None:
    data = pd.DataFrame({"id": [1], "base": [20.0], "alt": [60.0]})
    said = {"id": "id", "baseline": "base", "lln": 10, "uln": 40}
    row = ts.plot.shift(data, "alt", **said).numbers.iloc[0]
    assert (row["lln"], row["uln"]) == (10, 40)
    row = ts.plot.shift(data, "alt", **said, multiples=True).numbers.iloc[0]
    assert (row["lln"], row["uln"]) == (0.25, 1)
    assert (row["baseline"], row["later"]) == (0.5, 1.5)
