"""Patterns of missing values: each cell and each number counted in pandas."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex
from matplotlib.patches import Rectangle
from odd import LONG, made, read
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot.missing import GONE, ROW, THERE

LABS = read("plot_labs").query("test.str.startswith('Alanine')")
PEOPLE = ts.subject_data(read("plot_people"), id="id", by="group")
WEEKS = sorted(LABS["week"].unique())


def grid(ax) -> list[tuple[bool, ...]]:
    """The patterns as they are drawn, from the top: dark is missing."""
    boxes = [
        (round(p.get_y() / ROW), p.get_x(), to_hex(p.get_facecolor()).upper())
        for p in ax.patches
        if isinstance(p, Rectangle) and p.get_facecolor()[3]
    ]
    assert {b[2] for b in boxes} <= {THERE, GONE}
    rows: dict[int, list[bool]] = {}
    for y, _, color in sorted(boxes):
        rows.setdefault(y, []).append(color == GONE)
    return [tuple(rows[y]) for y in sorted(rows)]


def beside(ax, y: int) -> list[str]:
    """The numbers in a row, from the left."""
    found = [
        (t.get_position()[0], t.get_text())
        for t in ax.texts
        if abs(t.get_position()[1] - (y + 0.5) * ROW) < 1e-6
    ]
    return [text for _, text in sorted(found)]


def spread(data: pd.DataFrame, subjects) -> pd.DataFrame:
    """One row for each subject, one column for each visit: is the value missing?"""
    out = data.dropna(subset="value").pivot_table(
        index="id", columns="week", values="value"
    )
    return out.reindex(index=subjects, columns=WEEKS).isna()


def percent(n: int, size: int) -> str:
    """A half is rounded up, as in the tables."""
    return f"{n} ({np.floor(1000 * n / size + 0.5) / 10:.1f}%)" if n else "0"


def below(ax, rows: int) -> np.ndarray:
    """The percents under the patterns, as they are written."""
    found = [(*t.get_position()[::-1], t.get_text()) for t in ax.texts]
    found = sorted(f for f in found if f[0] > rows * ROW)
    lines = sorted({f[0] for f in found})
    return np.array([[float(f[2]) for f in found if f[0] == y] for y in lines])


def test_every_pattern_and_number_by_visit() -> None:
    plot = PEOPLE.plot.missing(LABS, "value", time="week", most=500)
    people = read("plot_people").set_index("id")
    gone = spread(LABS, people.index)
    ax = plot.axes
    want = gone.value_counts()
    drawn = grid(ax)
    assert set(drawn) == set(want.index)
    assert [want[d] for d in drawn] == sorted(want, reverse=True)
    names = plot.numbers["group"].unique().tolist()
    assert len(names) == 3
    sizes = people["group"].value_counts()
    for y, kind in enumerate(drawn):
        who = people.loc[gone.index[(gone == list(kind)).all(axis=1)], "group"]
        counts = who.value_counts()
        assert beside(ax, y) == [percent(counts.get(g, 0), sizes[g]) for g in names]
    shares = 100 * gone.groupby(people["group"]).mean().loc[names]
    np.testing.assert_allclose(below(ax, len(drawn)), shares, atol=0.0501)
    have = plot.numbers.query("kind == 'column'").pivot(
        index="group", columns="missing", values="percent"
    )
    np.testing.assert_allclose(have.loc[names, [str(w) for w in WEEKS]], shares)
    check_readable(plot)


def test_the_note_counts_who_left() -> None:
    plot = PEOPLE.plot.missing(LABS, "value", time="week")
    gone = spread(LABS, read("plot_people")["id"]).to_numpy()
    full = (~gone).all(axis=1)
    left = np.array([g.any() and g[int(np.argmax(g)) :].all() for g in gone])
    text = " ".join(plot.notes)
    assert f"{full.sum()} of {len(gone)} subjects" in text
    back = len(gone) - full.sum() - left.sum()
    assert f"Missing from one visit onward: {left.sum()} subjects." in text
    assert f"Missing intermittently: {back} subjects." in text


def table() -> pd.DataFrame:
    rng = np.random.default_rng(2)
    out = made(200, 2)
    for name, share in (("a", 0.3), ("b", 0.1), ("c", 0.0)):
        out[name] = np.where(rng.random(200) < share, None, "yes")
    return out


def test_columns() -> None:
    data = table()
    plot = ts.plot.missing(data, ["a", "b", "x"], by="arm", id="id", total=True)
    want = data[["a", "b", "x"]].isna().value_counts()
    drawn = grid(plot.axes)
    assert set(drawn) == set(want.index)
    assert [beside(plot.axes, y)[-1] for y in range(len(drawn))] == [
        percent(want[d], 200) for d in drawn
    ]
    top = plot.numbers.query("kind == 'pattern' and group == 'Total'")
    assert top["missing"].to_list()[:2] == ["none", "a"]
    check_readable(plot)


def test_without_columns_all_with_a_gap() -> None:
    plot = ts.plot.missing(table(), by="arm", id="id")
    assert plot.numbers.query("kind == 'column'")["missing"].unique().tolist() == [
        "y", "a", "b",
    ]  # fmt: skip
    assert "Not shown: 2 columns with no missing values." in plot.notes
    check_readable(plot)


def test_a_subject_without_a_row_lacks_everything() -> None:
    people = read("plot_people")
    some = LABS[LABS["id"] != people["id"].iloc[0]]
    plot = PEOPLE.plot.missing(some, "value", time="week", most=500)
    frame = plot.numbers
    all_gone = ", ".join(map(str, WEEKS))
    want = spread(some, people["id"]).all(axis=1).sum()
    assert want >= 1
    assert frame.loc[frame["missing"] == all_gone, "n"].sum() == want


def test_a_row_without_a_value_is_a_gap() -> None:
    data = pd.DataFrame({"id": [1, 1, 2, 2], "week": [2, 4] * 2, "y": [5, 3, 4, None]})
    plot = ts.plot.missing(data, "y", time="week", id="id")
    assert sorted(grid(plot.axes)) == [(False, False), (False, True)]


def test_rare_patterns_share_a_row() -> None:
    rng = np.random.default_rng(3)
    data = pd.DataFrame(np.where(rng.random((300, 8)) < 0.25, np.nan, 1.0))
    data.columns = [f"q{i}" for i in range(8)]
    plot = ts.plot.missing(data, list(data.columns), most=5)
    want = data.isna().value_counts()
    assert len(grid(plot.axes)) == 5
    assert f"{len(want) - 5} rarer patterns" in words(plot.figure)
    rows = plot.numbers.query("kind == 'pattern'")
    assert rows["n"].sum() == 300
    assert rows["n"].iloc[-1] == 300 - want.iloc[:5].sum()
    check_readable(plot)


@pytest.mark.parametrize("groups", range(1, 9))
@pytest.mark.parametrize("columns", [1, 6, 24])
def test_groups_and_columns(groups: int, columns: int) -> None:
    rng = np.random.default_rng(groups)
    data = made(400, groups)
    names = [f"Answer {i}" for i in range(columns)]
    for name in names:
        data[name] = np.where(rng.random(400) < 0.02, np.nan, 1.0)
    plot = ts.plot.missing(data, names, by="arm", id="id")
    kinds = data[names].isna().value_counts()
    assert len(grid(plot.axes)) == (len(kinds) if len(kinds) <= 16 else 15)
    rows = plot.numbers.query("kind == 'pattern'")
    assert rows["n"].sum() == 400
    assert plot.figure.get_size_inches()[0] <= 7.21
    check_readable(plot)


@pytest.mark.parametrize("rows", [1, 2])
def test_very_few_subjects(rows: int) -> None:
    plot = ts.plot.missing(made(9).head(rows), ["x", "y"], id="id")
    assert grid(plot.axes) == [(False, False)]
    check_readable(plot)


def test_no_subject() -> None:
    check_readable(ts.plot.missing(made(9).head(0), ["x", "y"], id="id"))


def test_long_names() -> None:
    data = table()
    data["arm"] = data["arm"].replace("Group 1", LONG)
    names = {"a": LONG, "b": LONG + " and more"}
    plot = ts.plot.missing(data, ["a", "b", "y"], by="arm", id="id", labels=names)
    check_readable(plot)


def test_wrong_questions() -> None:
    data = table()
    with pytest.raises(InputError, match="several rows"):
        ts.plot.missing(pd.concat([data, data]), ["a"], id="id")
    with pytest.raises(InputError, match="no value is missing"):
        ts.plot.missing(data[["id", "x"]], id="id")
    with pytest.raises(InputError, match="one column"):
        ts.plot.missing(LABS, ["value", "low"], time="week", id="id")
    with pytest.raises(InputError, match="each column once"):
        ts.plot.missing(data, ["a", "a"], id="id")
    with pytest.raises(InputError, match="most="):
        ts.plot.missing(data, ["a"], id="id", most=0)
    wide = pd.DataFrame(np.ones((5, 90)), columns=[f"c{i}" for i in range(90)])
    with pytest.raises(InputError, match="do not fit"):
        ts.plot.missing(wide, [*wide.columns])


def test_the_note_about_one_subject() -> None:
    data = pd.DataFrame(
        {"id": [1, 1, 1, 2, 2, 2, 3, 3, 3], "week": [1, 2, 3] * 3}
        | {"pain": [1, None, None, 4, None, 6, 7, 8, 9]}
    )
    plot = ts.plot.missing(data, "pain", time="week", id="id")
    assert plot.notes[-2] == (
        "Missing from one visit onward: 1 subject. Missing intermittently: 1 subject."
    )
