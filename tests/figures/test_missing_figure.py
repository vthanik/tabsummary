"""Patterns of missing values: each cell and each number counted in pandas."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, plain, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / f"{name}.csv")


def made(n: int, groups: int = 2) -> pd.DataFrame:
    """Made-up subjects with two measurements, one of them not complete."""
    rng = np.random.default_rng(1)
    x = np.round(rng.lognormal(3.2, 0.4, n), 1)
    y = np.round(x * rng.lognormal(0.1, 0.35, n), 1)
    if n > 20:
        y[n // 2 : n // 2 + 3] = np.nan
    arm = [f"Group {i % groups + 1}" for i in range(n)]
    return pd.DataFrame({"id": np.arange(n), "arm": arm, "x": x, "y": y})


LABS = read("plot_labs").query("test.str.startswith('Alanine')")
PEOPLE = ts.subject_data(read("plot_people"), id="id", by="group")
WEEKS = sorted(LABS["week"].unique())


def grid(plot) -> list[tuple[bool, ...]]:
    """The patterns as they are drawn, from the top: dark is missing."""
    (one,) = plot._layout_of().plots
    cells = [
        (round((low + high) / 2), (left + right) / 2, m.group == "No value")
        for m in one.marks
        if m.part == "cells"
        for left, right, low, high in zip(m.x, m.x2, m.y, m.y2, strict=True)
    ]
    rows: dict[int, list[bool]] = {}
    for y, _, gone in sorted(cells):
        rows.setdefault(y, []).append(gone)
    return [tuple(rows[y]) for y in sorted(rows)]


def table_of(plot, part: str) -> list[list[str]]:
    """The texts of one part, row by row, each from the left."""
    rows: dict[int, list[tuple[float, str]]] = {}
    for t in plot._layout_of().texts:
        if t.part == part:
            rows.setdefault(round(-t.y), []).append((t.x, plain(t.line)))
    return [[text for _, text in sorted(rows[y])] for y in sorted(rows)]


def beside(plot, y: int) -> list[str]:
    """The numbers in a row, from the left. Two lines are the headings."""
    return table_of(plot, "text_columns")[2:][y]


def spread(data: pd.DataFrame, subjects) -> pd.DataFrame:
    """One row for each subject, one column for each visit: is the value missing?"""
    out = data.dropna(subset="value").pivot_table(
        index="id", columns="week", values="value"
    )
    return out.reindex(index=subjects, columns=WEEKS).isna()


def percent(n: int, size: int) -> str:
    """A half is rounded up, as in the tables."""
    return f"{n} ({np.floor(1000 * n / size + 0.5) / 10:.1f}%)" if n else "0"


def below(plot) -> np.ndarray:
    """The percents under the patterns, as they are written, without the names."""
    rows = [r for r in table_of(plot, "axis_table") if len(r) > 1]
    return np.array([[float(v) for v in r[1:]] for r in rows])


def test_every_pattern_and_number_by_visit() -> None:
    plot = PEOPLE.plot.missing(LABS, "value", x="week", most=500)
    people = read("plot_people").set_index("id")
    gone = spread(LABS, people.index)
    want = gone.value_counts()
    drawn = grid(plot)
    assert set(drawn) == set(want.index)
    assert [want[d] for d in drawn] == sorted(want, reverse=True)
    names = plot.numbers["group"].unique().tolist()
    assert len(names) == 3
    sizes = people["group"].value_counts()
    for y, kind in enumerate(drawn):
        who = people.loc[gone.index[(gone == list(kind)).all(axis=1)], "group"]
        counts = who.value_counts()
        assert beside(plot, y) == [percent(counts.get(g, 0), sizes[g]) for g in names]
    shares = 100 * gone.groupby(people["group"]).mean().loc[names]
    np.testing.assert_allclose(below(plot), shares, atol=0.0501)
    have = plot.numbers.query("kind == 'column'").pivot(
        index="group", columns="missing", values="percent"
    )
    np.testing.assert_allclose(have.loc[names, [str(w) for w in WEEKS]], shares)
    assert faults(plot._layout_of()) == []


def test_the_note_counts_who_left() -> None:
    plot = PEOPLE.plot.missing(LABS, "value", x="week")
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
    drawn = grid(plot)
    assert set(drawn) == set(want.index)
    assert [beside(plot, y)[-1] for y in range(len(drawn))] == [
        percent(want[d], 200) for d in drawn
    ]
    top = plot.numbers.query("kind == 'pattern' and group == 'Total'")
    assert top["missing"].to_list()[:2] == ["none", "a"]
    assert faults(plot._layout_of()) == []


def test_without_columns_all_with_a_gap() -> None:
    plot = ts.plot.missing(table(), by="arm", id="id")
    assert plot.numbers.query("kind == 'column'")["missing"].unique().tolist() == [
        "y", "a", "b",
    ]  # fmt: skip
    assert "Not shown: 2 variables with no missing values." in plot.notes
    assert faults(plot._layout_of()) == []


def test_a_subject_without_a_row_lacks_everything() -> None:
    people = read("plot_people")
    some = LABS[LABS["id"] != people["id"].iloc[0]]
    plot = PEOPLE.plot.missing(some, "value", x="week", most=500)
    frame = plot.numbers
    all_gone = ", ".join(map(str, WEEKS))
    want = spread(some, people["id"]).all(axis=1).sum()
    assert want >= 1
    assert frame.loc[frame["missing"] == all_gone, "n"].sum() == want


def test_a_row_without_a_value_is_a_gap() -> None:
    data = pd.DataFrame({"id": [1, 1, 2, 2], "week": [2, 4] * 2, "y": [5, 3, 4, None]})
    plot = ts.plot.missing(data, "y", x="week", id="id")
    assert sorted(grid(plot)) == [(False, False), (False, True)]


def test_rare_patterns_share_a_row() -> None:
    rng = np.random.default_rng(3)
    data = pd.DataFrame(np.where(rng.random((300, 8)) < 0.25, np.nan, 1.0))
    data.columns = [f"q{i}" for i in range(8)]
    plot = ts.plot.missing(data, list(data.columns), most=5)
    want = data.isna().value_counts()
    assert len(grid(plot)) == 5
    assert f"{len(want) - 5} rarer patterns" in texts(plot._layout_of())
    rows = plot.numbers.query("kind == 'pattern'")
    assert rows["n"].sum() == 300
    assert rows["n"].iloc[-1] == 300 - want.iloc[:5].sum()
    assert faults(plot._layout_of()) == []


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
    assert len(grid(plot)) == (len(kinds) if len(kinds) <= 16 else 15)
    rows = plot.numbers.query("kind == 'pattern'")
    assert rows["n"].sum() == 400
    assert plot._layout_of().width <= 7.21 * 72
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize("rows", [1, 2])
def test_very_few_subjects(rows: int) -> None:
    plot = ts.plot.missing(made(9).head(rows), ["x", "y"], id="id")
    assert grid(plot) == [(False, False)]
    assert faults(plot._layout_of()) == []


def test_no_subject() -> None:
    page = ts.plot.missing(made(9).head(0), ["x", "y"], id="id")._layout_of()
    assert "No values" in texts(page) and faults(page) == []


def test_long_names() -> None:
    data = table()
    data["arm"] = data["arm"].replace("Group 1", LONG)
    names = {"a": LONG, "b": LONG + " and more"}
    plot = ts.plot.missing(data, ["a", "b", "y"], by="arm", id="id", labels=names)
    assert faults(plot._layout_of()) == []


def test_wrong_questions() -> None:
    data = table()
    with pytest.raises(InputError, match="several rows"):
        ts.plot.missing(pd.concat([data, data]), ["a"], id="id")
    with pytest.raises(InputError, match="no value is missing"):
        ts.plot.missing(data[["id", "x"]], id="id")
    with pytest.raises(InputError, match="one variable"):
        ts.plot.missing(LABS, ["value", "low"], x="week", id="id")
    with pytest.raises(InputError, match="each variable once"):
        ts.plot.missing(data, ["a", "a"], id="id")
    with pytest.raises(InputError, match="most="):
        ts.plot.missing(data, ["a"], id="id", most=0)
    wide = pd.DataFrame(np.ones((5, 90)), columns=[f"c{i}" for i in range(90)])
    with pytest.raises(InputError, match=r"layout\(width="):
        ts.plot.missing(wide, [*wide.columns])._layout_of()


def test_the_note_about_one_subject() -> None:
    data = pd.DataFrame(
        {"id": [1, 1, 1, 2, 2, 2, 3, 3, 3], "week": [1, 2, 3] * 3}
        | {"pain": [1, None, None, 4, None, 6, 7, 8, 9]}
    )
    plot = ts.plot.missing(data, "pain", x="week", id="id")
    assert plot.notes[-1] == (
        "Missing from one visit onward: 1 subject. Missing intermittently: 1 subject."
    )


# ---- what is changed with a method


def test_the_colors_of_the_cells() -> None:
    plot = ts.plot.missing(table(), ["a", "b"], id="id").cells(
        group="No value", color="#123456"
    )
    assert "#123456" in plot._bytes("svg").decode().lower()
    assert "Value" in texts(plot._layout_of(), "legend")


def test_numbers_instead_of_percents() -> None:
    data = table()
    plot = ts.plot.missing(data, ["a", "b"], by="arm", id="id").axis_table("n")
    want = data[["a", "b"]].isna().groupby(data["arm"]).sum()
    np.testing.assert_array_equal(below(plot), want)
    assert ["Missing (n)"] in table_of(plot, "axis_table")
    none = plot.axis_table(visible=False).text_columns(visible=False)
    assert not table_of(none, "axis_table") and not table_of(none, "text_columns")


def test_the_percents_of_many_columns_are_turned() -> None:
    rng = np.random.default_rng(4)
    names = [f"q{i}" for i in range(36)]
    data = pd.DataFrame(np.where(rng.random((300, 36)) < 0.1, np.nan, 1.0))
    data.columns = names
    plot = ts.plot.missing(data, names, most=4)
    page = plot._layout_of()
    found = sorted((t.x, t) for t in page.texts if t.part == "axis_table")
    assert {t.rotation for _, t in found[1:]} == {90}
    want = 100 * data.isna().mean()
    np.testing.assert_allclose([float(plain(t.line)) for _, t in found[1:]], want,
                               atol=0.0501)  # fmt: skip
    assert faults(page) == [] and page.width <= 7.21 * 72


def test_the_groups_are_there_when_the_figure_is_wide() -> None:
    data = made(400, 8)
    names = [f"Answer {i}" for i in range(24)]
    rng = np.random.default_rng(5)
    for name in names:
        data[name] = np.where(rng.random(400) < 0.02, np.nan, 1.0)
    plot = ts.plot.missing(data, names, by="arm", id="id")
    assert "Patterns are shown for all groups combined." in plot.notes
    assert "Group 1" not in texts(plot._layout_of(), "text_columns")
    more = plot.layout(width=10).text_columns("Group 1", "Subjects")
    assert "Group 1" in " ".join(texts(more._layout_of(), "text_columns"))


@pytest.mark.parametrize("size", [5, 12])
def test_small_and_large_letters(size: int) -> None:
    plot = PEOPLE.plot.missing(LABS, "value", x="week").font(fontsize=size)
    assert faults(plot._layout_of()) == []


def test_a_narrow_figure() -> None:
    plot = ts.plot.missing(LABS, "value", x="week", id="id")
    page = plot.layout(width=3.5)._layout_of()
    assert page.width == 3.5 * 72 and faults(page) == []


def test_visits_as_dates() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 1, 2],
            "day": pd.to_datetime(["2026-01-05", "2026-02-02", "2026-01-05"]),
            "pain": [5, 3, 4],
        }
    )
    plot = ts.plot.missing(data, "pain", x="day", id="id")
    assert sorted(grid(plot)) == [(False, False), (False, True)]
    assert faults(plot._layout_of()) == []


def test_polars_gives_the_same_picture() -> None:
    data = table()
    a = ts.plot.missing(data, ["a", "b"], by="arm", id="id")
    b = ts.plot.missing(pl.from_pandas(data), ["a", "b"], by="arm", id="id")
    assert isinstance(b.numbers, pl.DataFrame)
    assert a._layout_of().texts == b._layout_of().texts
