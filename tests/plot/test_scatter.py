"""Scatter plot: points as in the data, lines, bands and correlations as in R."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from odd import LONG, expected, in_order, made, points, read
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
LABS = LABS.assign(start=LABS["value"] - LABS["change"])
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)
R = expected("plot_points")
THREE = [0, 39, 100]


def lines(ax):
    """The regression lines: no symbols, many places."""
    return [v for v in ax.lines if len(v.get_xdata()) == 101]


def want(test: str, name: str) -> list[float]:
    return [R[test, f"{name}{i}"] for i in (1, 2, 3)]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_points_and_who_is_missing(engine: str) -> None:
    data = LABS if engine == "pandas" else pl.from_pandas(LABS)
    plot = SUBJECTS.plot.scatter(data, "start", "value")
    both = LABS[["start", "value"]].dropna()
    np.testing.assert_allclose(points(plot.axes), in_order(both))
    people = read("plot_people")
    assert plot.notes[0].startswith(
        f"{len(people) - len(both)} of {len(people)} subjects are not shown"
    )
    twice = len(both) - len(both.drop_duplicates())
    assert f"{twice} points coincide with another point." in plot.notes
    check_readable(plot)


@pytest.mark.parametrize("scale", ["linear", "log"])
def test_lines_and_bands_as_r(scale: str) -> None:
    plot = SUBJECTS.plot.scatter(
        LABS, "start", "value", line=True, x_axis=scale, y_axis=scale
    )
    ax = plot.axes
    word = "log" if scale == "log" else "straight"
    for name, line, band in zip(ARMS, lines(ax), ax.collections, strict=True):
        test = f"scatter {word} {name}"
        np.testing.assert_allclose(line.get_ydata()[THREE], want(test, "line"))
        x, edge = line.get_xdata(), band.get_paths()[0].vertices
        for place, low, high in zip(
            x[THREE], want(test, "low"), want(test, "high"), strict=True
        ):
            here = edge[np.isclose(edge[:, 0], place), 1]
            np.testing.assert_allclose([here.min(), here.max()], [low, high])
        assert f"{R[test, 'slope']:.{3 if scale == 'log' else 2}f} (" in " ".join(
            words(plot.figure)
        )
        one = LABS[LABS["group"] == name]["start"]
        np.testing.assert_allclose([x[0], x[-1]], [one.min(), one.max()])
    numbers = plot.numbers.query("group == 'Placebo'").sort_values("x")
    test = f"scatter {word} Placebo"
    first = numbers.iloc[0]
    np.testing.assert_allclose(
        [first["line"], first["low"], first["high"]],
        [want(test, k)[0] for k in ("line", "low", "high")],
    )
    logs = any("Based on the logarithms of x and y" in t for t in plot.notes)
    assert logs == (scale == "log")
    check_readable(plot)


def test_smooth_line_as_r() -> None:
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", line="smooth")
    for name, line in zip(ARMS, lines(plot.axes), strict=True):
        np.testing.assert_allclose(
            line.get_ydata()[THREE], want(f"scatter smooth {name}", "line"), rtol=1e-6
        )


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlation_as_r(method: str) -> None:
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", correlation=method)
    seen = words(plot.figure)
    for name in ARMS:
        cell = seen[seen.index(name) + 2]
        assert cell.startswith(f"{R[f'scatter r {name}', method]:.2f} (")
    one = LABS[LABS["group"] == "Placebo"]
    plot = ts.plot.scatter(one, "start", "value", id="id", correlation=method)
    note = next(t for t in plot.notes if "correlation" in t)
    assert f"{R['scatter r Placebo', method]:.2f} (95% CI" in note
    n = one[["start", "value"]].dropna().shape[0]
    assert note.endswith(f"n = {n}.")


def test_panels() -> None:
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", panels="group")
    for ax, name in zip(plot.axes, ARMS, strict=True):
        one = LABS[LABS["group"] == name][["start", "value"]].dropna()
        np.testing.assert_allclose(points(ax), in_order(one))
        r = R[f"scatter r {name}", "pearson"]
        assert ax.get_title(loc="left") == f"{name}\nr = {r:.2f}, n = {len(one)}"
    check_readable(plot)


def test_several_rows_of_a_subject() -> None:
    data = pd.concat([made(20), made(20, seed=2)])
    plot = ts.plot.scatter(data, "x", "y", id="id")
    assert any("treat all points as independent" in t for t in plot.notes)
    assert "2 of 40 rows are not shown: 2 with missing y." in plot.notes
    with pytest.raises(InputError, match="has several points"):
        ts.plot.scatter(data, "x", "y", id="id", marks={"A": {"where": {"id": [1]}}})


def test_subjects_are_the_data() -> None:
    plot = SUBJECTS.plot.scatter("age", "age", correlation=False)
    assert len(points(plot.axes)) == len(read("plot_people"))
    assert "correlation" not in " ".join(plot.notes)


@pytest.mark.parametrize("n", [0, 1, 2, 3, 500])
@pytest.mark.parametrize("groups", [1, 8])
@pytest.mark.parametrize("line", ["straight", "smooth"])
def test_odd_numbers_of_subjects(n: int, groups: int, line: str) -> None:
    data = made(n, groups)
    plot = ts.plot.scatter(data, "x", "y", by="arm" if n else None, line=line)
    check_readable(plot)
    assert len(points(plot.axes)) == max(n - 1, 0)


def test_equal_values_and_long_names() -> None:
    data = made(30).assign(x=5.0)
    plot = ts.plot.scatter(data, "x", "y", by="arm", line=True)
    assert "No line because of too few points: Group 1, Group 2." in plot.notes
    check_readable(plot)
    data = made(30).assign(arm=lambda d: d["arm"] + " " + LONG)
    for more in ({"by": "arm"}, {"panels": "arm"}):
        plot = ts.plot.scatter(
            data, "x", "y", line=True, labels={"x": LONG, "y": LONG}, **more
        )
        check_readable(plot)


def test_errors_say_what_to_write() -> None:
    data = made(6)
    with pytest.raises(InputError, match="name a column with y"):
        ts.plot.scatter(data, "x")
    with pytest.raises(InputError, match="Write the table first"):
        ts.plot.scatter("x", data, "y")
    with pytest.raises(InputError, match="log axis has no place"):
        ts.plot.scatter(data.assign(x=0), "x", "y", x_axis="log")
    with pytest.raises(InputError, match="line"):
        ts.plot.scatter(data, "x", "y", line="curved")


def test_n_in_the_legend_counts_subjects_if_there_are_panels():
    table = pd.DataFrame(
        [
            {"id": i, "arm": "AB"[i % 2], "test": t, "x": i + t, "y": i * t}
            for i in range(20) for t in range(1, 5)
        ]
    )  # fmt: skip
    more = {"id": "id", "by": "arm", "panels": "test"}
    for plot in (
        ts.plot.scatter(table, "x", "y", **more, legend_numbers="n"),
        ts.plot.qq(table, "x", **more),
        ts.plot.bland_altman(table, "x", "y", **more),
    ):
        text = [f"{e.label} {e.cells}" for e in plot.pages[0].sections[0].entries]
        assert all("10" in t and "40" not in t for t in text), text
    whole = ts.plot.scatter(table, "x", "y", id="id", by="arm", legend_numbers="n")
    assert whole.pages[0].sections[0].entries[0].cells == ("40",)


def test_a_line_without_its_band() -> None:
    full = SUBJECTS.plot.scatter(LABS, "start", "value", line=True)
    bare = SUBJECTS.plot.scatter(LABS, "start", "value", line=True, bands=False)
    assert len(full.axes.collections) == len(ARMS) and not len(bare.axes.collections)
    for a, b in zip(lines(full.axes), lines(bare.axes), strict=True):
        np.testing.assert_array_equal(a.get_ydata(), b.get_ydata())
    assert "low" in full.numbers and "low" not in bare.numbers
    text = " ".join(bare.notes)
    assert "for the mean" not in text and "least-squares regression." in text


def test_the_help_of_line_names_all_words() -> None:
    said = ts.plot.scatter.__doc__.split(" line: ")[1].split(" bands: ")[0]
    for word in ("True", '"straight"', '"smooth"'):
        assert f"``{word}``" in said


@pytest.mark.parametrize("more", [{}, {"line": "smooth"}])
def test_a_band_needs_a_straight_line(more) -> None:
    with pytest.raises(InputError, match='bands=True needs line="straight"'):
        SUBJECTS.plot.scatter(LABS, "start", "value", bands=True, **more)
    SUBJECTS.plot.scatter(LABS, "start", "value", bands=False, **more)
