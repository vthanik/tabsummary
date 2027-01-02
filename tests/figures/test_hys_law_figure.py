"""Liver safety figure: points, counts and names against a count in pandas."""

from __future__ import annotations

import looking
import numpy as np
import pandas as pd
import polars as pl
import pytest

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._measure import plain

ASK = {"id": "id", "parameter": "test", "liver": ["ALT", "AST"], "bilirubin": "BILI"}
HY = "Possible Hy's law"


def texts(plot) -> list[str]:
    return looking.texts(plot._layout_of())


def faults(plot) -> list[str]:
    return looking.faults(plot._layout_of())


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
                rows.append(
                    (f"P{i:03}", f"Group {i % groups + 1}", test, day, value, limit)
                )
        rows.append((f"P{i:03}", f"Group {i % groups + 1}", "Other", 14, -5.0, 0))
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


def draw(data=None, **more) -> ts.plot.Figure:
    table = labs(60) if data is None else data
    return ts.plot.hys_law(table, "value", **{"uln": "top", **ASK, **more})


def symbols(plot, panel: int = 0):
    page = plot._layout_of().plots[panel]
    return [m for m in page.marks if m.part == "points"]


def drawn(plot, panel: int = 0) -> np.ndarray:
    some = symbols(plot, panel)
    out = np.column_stack(
        [np.concatenate([m.x for m in some]), np.concatenate([m.y for m in some])]
    )
    return out[np.lexsort(out.T)]


def in_order(table: pd.DataFrame) -> np.ndarray:
    out = table.to_numpy(float)
    return out[np.lexsort(out.T)]


@pytest.mark.parametrize("within", [None, 30, 60])
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_points_and_counts(within: float | None, engine: str) -> None:
    data = labs(200)
    want = counted(data, within)
    more = {} if within is None else {"time": "day", "within_days": within}
    plot = draw(data if engine == "pandas" else pl.from_pandas(data), by="arm", **more)
    np.testing.assert_allclose(drawn(plot), in_order(want[["liver", "bili"]]))
    high, yellow = want["liver"] >= 3, want["bili"] > 2
    late = int((high & yellow & ~want["possible"]).sum())
    assert (late > 0) == (within is not None)
    seen = texts(plot)
    many = f"{want['possible'].sum()}" + (f" (+{late})" if late else "")
    assert f"{HY}: {many}" in seen
    assert f"High bilirubin only: {(yellow & ~high).sum()}" in seen
    assert f"High ALT or AST only: {(high & ~yellow).sum()}" in seen
    assert f"Neither high: {(~high & ~yellow).sum()}" in seen
    assert sum(len(m.x) for m in symbols(plot) if m.own["marker"] == "x") == late
    results = plot.results if engine == "pandas" else plot.results.to_pandas()
    arm = data.groupby("id")["arm"].first()
    for name in ("Group 1", "Group 2"):
        one = want[arm == name]
        found = results[results["group"] == name].set_index("statistic")["value"]
        assert found["n"] == len(one) and found["possible"] == one["possible"].sum()
    assert not faults(plot)


def test_who_needs_a_review_has_a_name() -> None:
    data = labs(20)
    want = counted(data, None)
    plot = draw(data)
    named = {t for t in texts(plot) if t in want.index}
    assert named == {*want.index[want["possible"]]} and named
    assert not named & {*texts(plot.data_labels(visible=False))}
    # With many cases, a note counts the names that have no room.
    many = draw(labs(900))
    asked = int(counted(labs(900), None)["possible"].sum())
    there = sum(t.startswith("P") and t[1:].isdigit() for t in texts(many))
    note = next(n for n in many.notes if "not shown for lack of space" in n)
    assert there + int(note.split()[0]) == asked


def test_the_limits_themselves() -> None:
    """3 times ALT is high, 2 times bilirubin is not, also after a division."""
    data = pd.DataFrame(
        {
            "id": [1, 1, 2, 2, 3, 3], "test": ["ALT", "BILI"] * 3,
            "value": [0.3, 2.1, 2.9, 2.1, 3, 2], "top": [0.1, 1, 1, 1, 1, 1],
        }
    )  # fmt: skip
    plot = draw(data, liver="ALT")
    assert plot.numbers["possible"].to_list() == [True, False, False]
    plot = draw(data, liver="ALT", limits=(2, 1.5))
    assert plot.numbers["possible"].to_list() == [True, True, True]
    assert "at least 2 times and total bilirubin more than 1.5" in " ".join(plot.notes)


def test_days_apart() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 1, 1, 2, 2], "test": ["ALT", "BILI", "ALT", "ALT", "BILI"],
            "value": [5, 3, 9, 5, 3], "day": [10, 40, 90, 10, 41],
        }
    )  # fmt: skip
    ask = {"liver": "ALT", "uln": 1, "time": "day"}
    plot = draw(data, **ask)
    # The highest ALT is 50 days away, but another high one is 30 days away.
    assert plot.numbers["possible"].to_list() == [True, False]
    assert drawn(plot).tolist() == [[5, 3], [9, 3]]
    apart = "1 with both values high, but not within 30 days of each other."
    assert apart in " ".join(plot.notes)
    assert "More than 30 days apart (1)" in texts(plot)
    assert "All" not in texts(plot)  # says nothing
    assert draw(data, **ask, within_days=31).numbers["possible"].all()
    data.loc[1, "day"] = np.nan
    plot = draw(data, **ask)
    assert not plot.numbers["possible"].any()
    assert "1 subject with both values high but missing days." in plot.notes[0]


def test_panels_and_percents_count_their_own() -> None:
    data = labs(120, 3)
    want = counted(data, None)
    arm = data.groupby("id")["arm"].first()
    plot = draw(data, panels="arm").data_labels("n (%)")
    for i, name in enumerate(sorted(arm.unique())):
        one = want[arm == name]
        np.testing.assert_allclose(drawn(plot, i), in_order(one[["liver", "bili"]]))
        high, yellow = one["liver"] >= 3, one["bili"] > 2
        page = plot._layout_of()
        some = [t for t in page.texts if t.panel == name and t.part == "data_labels"]
        seen = [plain(t.line) for t in some if "(" in plain(t.line)]
        assert sorted(seen) == sorted(
            f"{v.sum()} ({100 * v.mean():.1f})"
            for v in (yellow & ~high, one["possible"], ~high & ~yellow, high & ~yellow)
            if v.any()
        )
    assert "the subjects with both tests in the panel." in " ".join(plot.notes)
    assert not faults(plot)


def test_the_counts_stay_in_their_quadrant_if_an_axis_is_turned() -> None:
    def left(plot) -> dict[str, float]:
        page = plot._layout_of()
        return {
            plain(t.line).split(":")[0]: t.x
            for t in page.texts
            if ": " in plain(t.line)
        }

    usual, turned = left(draw()), left(draw().x_axis(reverse=True))
    assert usual["Neither high"] < usual[HY] and turned["Neither high"] > turned[HY]


def test_note_counts_who_is_missing() -> None:
    data = labs(20)
    data = data[~((data["id"] == "P003") & (data["test"] == "BILI"))]
    data = data[~((data["id"] < "P002") & data["test"].isin(["ALT", "AST"]))]
    data = data[data["id"] != "P009"]
    people = pd.DataFrame({"id": [f"P{i:03}" for i in range(20)]})
    assert draw(data, subject_data=people).notes[0] == (
        "4 of 20 subjects are not shown: 1 with no row in the data, "
        "2 with no liver value, 1 with no bilirubin value."
    )


def test_a_value_of_0_is_an_arrow_at_the_edge() -> None:
    for tests in (["ALT", "AST"], ["BILI"], ["ALT", "AST", "BILI"]):
        data = labs(10)
        zero = (data["id"] == "P001") & data["test"].isin(tests)
        plot = draw(data.assign(value=data["value"].where(~zero, 0)))
        assert "has no place on a log axis (1)." in " ".join(plot.notes)
        assert "Outside" not in " ".join(plot.notes)


@pytest.mark.parametrize("n", [1, 2, 700])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_of_subjects(n: int, groups: int) -> None:
    plot = draw(labs(n, groups), by="arm").x_axis(limits=(None, 5))
    assert len(drawn(plot)) == n == len(plot.numbers)
    assert not faults(plot)


def test_no_rows_and_long_names() -> None:
    data = labs(30)
    with pytest.warns(SummaryWarning, match="It holds nothing"):
        assert "No values" in texts(draw(data[:0]))
    data["arm"] += " with a very long name, twice a day before the meals"
    for more in ({"by": "arm"}, {"panels": "arm"}):
        assert not faults(draw(data, **more))


def test_hys_law_is_about_alt_and_ast() -> None:
    table = labs(120)
    table["test"] = table["test"].replace({"ALT": "ALP"})
    plot = draw(table, liver="ALP", by="arm")
    shown = texts(plot)
    assert any(t.startswith("Both high: ") for t in shown) and "Both high" in shown
    every = " ".join([*shown, *plot.notes, plot._spec.alt])
    assert "Hy's" not in every and "Both high = ALP at least 3 times" in every


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({"id": None}, 'write id="subject" for the variable with the subject'),
        ({"parameter": None}, 'write parameter="test"'),
        ({"bilirubin": "ALT"}, "names a test that is in liver= too"),
        ({"bilirubin": "XY"}, r"bilirubin=: test never holds 'XY'\. It holds: 'ALT'"),
        ({"liver": "ALAT"}, "liver=: test never holds 'ALAT'"),
        ({"uln": 0}, "a variable or a number above 0"),
        ({"limits": 3}, "write two multiples"),
        ({"within_days": 30}, "within_days= needs time="),
        ({"stats": "%"}, "stats"),
    ],
)
def test_errors_say_what_to_write(more: dict, message: str) -> None:
    with pytest.raises(InputError, match=message):
        draw(labs(4), **more)


def test_wrong_values() -> None:
    with pytest.raises(InputError, match="an upper limit is 0 or less"):
        draw(labs(4).assign(top=0))
    with pytest.raises(InputError, match="a value is below 0"):
        draw(labs(4).assign(value=-1))


@pytest.mark.parametrize("wide", [3.5, 7])
def test_the_text_of_a_corner_does_not_lie_on_the_threshold(wide) -> None:
    page = draw(labs(40)).layout(width=wide)._layout_of()
    (at,) = {s.x for s in page.strokes if s.part == "reflines" and s.x == s.x2}
    crossed = [t for t in page.texts if t.part == "data_labels"
               and t.corners[:, 0].min() < at < t.corners[:, 0].max()]  # fmt: skip
    free = [b for b in page.boxes if not b.behind and b.x < at < b.x + b.w]
    assert len(crossed) == len(free)
    assert bool(crossed) == (wide == 3.5)
    for t, b in zip(crossed, free, strict=True):
        low, high = t.corners[:, 1].min(), t.corners[:, 1].max()
        assert b.y <= low + 1 and b.y + b.h >= high - 1


NEEDED = ["y", "id", "parameter", "liver", "bilirubin", "uln"]


@pytest.mark.parametrize("given", [[], ["y"], ["parameter", "uln"], NEEDED[:-1]])
def test_all_missing_arguments_are_named_at_once(given: list[str]) -> None:
    words = {"y": "value", "uln": "top", **ASK}
    with pytest.raises(InputError) as found:
        ts.plot.hys_law(labs(4), **{word: words[word] for word in given})
    told = [word for word in NEEDED if f"{word}=" in str(found.value)]
    assert told == [word for word in NEEDED if word not in given]


def test_a_study_knows_the_subject() -> None:
    data = labs(4)
    people = data[["id", "arm"]].drop_duplicates()
    study = ts.subject_data(people, id="id", by="arm")
    with pytest.raises(InputError) as found:
        study.plot.hys_law(data)
    assert "id=" not in str(found.value) and "uln=" in str(found.value)
