"""A second axis at the top or at the right: the same values, or in another unit."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from looking import faults
from test_survival_figure import draw

import tabsummary as ts
from tabsummary._errors import InputError
from tabsummary.plot._measure import plain

DATA = pd.DataFrame(
    {
        "month": [0.0, 6, 12, 18, 24],
        "mg": [1.0, 40, 90, 150, 200],
        "day": pd.date_range("2024-01-01", periods=5, freq="MS"),
    }
)


def points(x="month", **words):
    return ts.plot.Figure(DATA, x=x, **words).add_points(y="mg")


def second(plot, which, part="tick_labels"):
    """The texts of the second axis, and where they stand along it."""
    page = plot._layout_of()
    assert faults(page) == []
    found = [t for t in page.texts if t.axis == f"{which}2" and t.part == part]
    i = 0 if which == "x" else 1
    middle = [t.corners.mean(axis=0)[i] for t in found]
    return page, [plain(t.line) for t in found], middle


@pytest.mark.parametrize("which", ["x", "y"])
def test_the_same_axis_once_more(which) -> None:
    page, texts, at = second(getattr(points(), f"{which}2_axis")(), which)
    first = [t for t in page.texts if t.axis == which and t.part == "tick_labels"]
    assert texts == [plain(t.line) for t in first] and len(texts) > 2
    i = "xy".index(which)
    np.testing.assert_allclose(at, [t.corners.mean(axis=0)[i] for t in first], atol=0.1)
    (area,) = page.plots
    end = area.bottom + area.high if which == "x" else area.left + area.wide
    for t in page.texts:
        if t.axis == f"{which}2":
            assert t.corners[:, 1 - i].min() > end


def test_another_unit() -> None:
    plot = points().y_axis(limits=(0, 200))
    plot = plot.y2_axis(label="Glucose (mmol/L)", multiply=0.0555, ticks="every 2")
    page, texts, at = second(plot, "y")
    assert texts == ["0", "2", "4", "6", "8", "10"]
    (area,) = page.plots
    values = (np.array(at) - area.bottom) / area.high * 200 * 0.0555
    np.testing.assert_allclose(values, [0, 2, 4, 6, 8, 10], atol=0.12)
    assert second(plot, "y", "axis_labels")[1] == ["Glucose (mmol/L)"]


def test_another_unit_with_another_zero() -> None:
    plot = points().x_axis(limits=(0, 20))
    plot = plot.x2_axis(label="F", multiply=1.8, add=32, ticks=[32, 50, 68])
    page, texts, at = second(plot, "x")
    (area,) = page.plots
    assert texts == ["32", "50", "68"]
    along = (np.array(at) - area.left) / area.wide
    np.testing.assert_allclose(along, [0, 0.5, 1], atol=0.01)


@pytest.mark.parametrize("add", [0, 1])
def test_another_unit_on_a_log_axis_turned_round(add) -> None:
    plot = points().y_axis(scale="log", limits=(1, 1000), reverse=True)
    page, texts, at = second(plot.y2_axis(label="g", multiply=0.001, add=add), "y")
    (area,) = page.plots
    along = 1 - (np.array(at) - area.bottom) / area.high
    assert len(at) > 1
    expected = [(float(t) - add) * 1000 for t in texts]
    np.testing.assert_allclose(1000**along, expected, rtol=0.05)


def test_own_words_minor_ticks_and_dates() -> None:
    names = {"Cycle 1": 0, "Cycle 2": 12}
    assert second(points().x2_axis(ticks=names), "x")[1] == [*names]
    plot = points().x_axis(ticks="every 6", minor_ticks=1).x2_axis()
    page = second(plot, "x")[0]
    lines = {k: [s for s in page.strokes if s.axis == k] for k in ("x", "x2")}
    assert [s.x for s in lines["x"]] == [s.x for s in lines["x2"]]
    page, texts, _ = second(points("day").x2_axis(), "x")
    assert texts == [
        plain(t.line) for t in page.texts if t.axis == "x" and t.part == "tick_labels"
    ]
    assert "2024" in texts


def test_panels_have_it_only_at_the_outside() -> None:
    data = pd.concat([DATA.assign(site=s) for s in "abcd"])
    plot = ts.plot.Figure(data, x="month", panels="site").add_points(y="mg")
    plot = plot.layout(columns=2).x2_axis(label="Years", multiply=1 / 12)
    page, texts, _ = second(plot.y2_axis(label="again"), "y", "axis_labels")
    assert texts == ["again", "again"]
    of = [t.panel for t in page.texts if t.axis == "x2" and t.part == "axis_labels"]
    assert of == ["a", "b"]


def test_what_stands_beyond_the_plot_stands_beyond_the_second_axis() -> None:
    plot = points().add_refline(x=12, label="One year").add_refline(y=50, label="Low")
    plot = plot.x2_axis(label="Years", multiply=1 / 12, ticks="every 1").y2_axis()
    page = second(plot, "x")[0]
    at = {plain(t.line): t.corners for t in page.texts}
    top = max(t.corners[:, 1].max() for t in page.texts if t.axis == "x2")
    right = max(t.corners[:, 0].max() for t in page.texts if t.axis == "y2")
    assert at["One year"][:, 1].min() >= top
    assert at["Low"][:, 0].min() >= right


def test_own_texts_change_it_and_it_can_be_hidden() -> None:
    plot = points().y2_axis(label="Glucose").replace_text({"Glucose": "Glukose"})
    assert second(plot, "y", "axis_labels")[1] == ["Glukose"]
    hidden = points().y2_axis(label="Glucose").y2_axis(visible=False)
    assert second(hidden, "y")[1] == []


def test_a_number_that_does_not_fit_is_left_out_not_covered() -> None:
    plot = points().x_axis(limits=(0, 24)).layout(width=2.4)
    texts = second(plot.x2_axis(label="Hours", multiply=720), "x")[1]
    assert len(texts) >= 2


def test_files(tmp_path) -> None:
    plot = points().borders().x2_axis().y2_axis(label="g", multiply=0.001)
    for kind in ("pdf", "png", "svg", "html"):
        plot.save(path := tmp_path / f"a.{kind}")
        assert path.stat().st_size > 1000


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"limits": (0, 3)}, "limits"),
        ({"multiply": 0, "label": "a"}, "multiply= is a number above 0"),
        ({"multiply": "2", "label": "a"}, "multiply= is a number above 0"),
        ({"add": "1", "label": "a"}, "add= is a number"),
        ({"multiply": 2}, r"another unit.*label="),
        ({"ticks": [-500]}, "none of these lies on the axis"),
    ],
)
def test_errors(words, says) -> None:
    with pytest.raises(InputError, match=says):
        points().y2_axis(**words)


def test_axes_without_numbers_have_no_second_one() -> None:
    with pytest.raises(InputError, match="dates, which have no other unit"):
        points("day").x2_axis(label="a", multiply=2)
    names = ts.plot.Figure(DATA.assign(a=[*"abcde"]), x="a").add_points(y="mg")
    with pytest.raises(InputError, match=r"x2_axis\(\): the x axis .* no numbers"):
        names.x2_axis()
    assert names.y2_axis()


def test_the_picture_of_the_parts_names_them() -> None:
    named = points().x2_axis(label="Months").y2_axis().show(names=True)
    known = {i.key: i for i in named._items}
    assert {"x2_axis", "y2_axis"} <= {*known}
    assert {"label", "multiply", "add"} <= {w for w, _, _ in known["y2_axis"].words}


def test_a_curve_does_not_lie_on_the_line_at_the_top() -> None:
    curve = draw()
    assert curve._layout_of().plots[0].y.scale.high == 100
    assert curve.x2_axis()._layout_of().plots[0].y.scale.high > 100
