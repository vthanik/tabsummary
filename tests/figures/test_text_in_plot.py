"""``add_text(loc=, border=, arrow_to=)`` and ``stats(border=)``.

What no test here sees: if an arrow crosses something on its way. That is the choice of
the user, and the pictures show it.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts
from test_every_figure import PEOPLE, TIME, VISITS

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._layout import Page, meets, rectangle

DATA = Path(__file__).parents[2] / "docs/examples/data"
DOSES = pd.DataFrame({"week": [0, 4, 8, 12], "dose": [60, 55, 48, 47]})


def own() -> Any:
    return ts.plot.Figure(DOSES, x="week").add_line(y="dose")


def curves(**more: Any) -> Any:
    return ts.plot.survival(PEOPLE, **TIME, by="arm", id="id", **more)


def text_of(page: Page, said: str) -> Any:
    return next(t for t in page.texts if "".join(r.text for r in t.line) == said)


def arrows(page: Page) -> list[Any]:
    return [m for m in page.marks if m.part == "arrows"]


def frames(page: Page) -> list[Any]:
    """The lines around a text, and not the white ground."""
    return [b for b in page.boxes if b.look.get("edgecolor")]


# ---- a corner of the plot


@pytest.mark.parametrize(
    ("loc", "right", "top"),
    [("upper right", True, True), ("lower left", False, False)],
)
def test_a_text_stands_in_a_corner(loc: str, right: bool, top: bool) -> None:
    page = own().y_axis(limits=(0, 100)).add_text("HR 0.43", loc=loc)._layout_of()
    plot, text = page.plots[0], text_of(page, "HR 0.43")
    middle = text.corners.mean(axis=0)
    assert (middle[0] > plot.left + plot.wide / 2) == right
    assert (middle[1] > plot.bottom + plot.high / 2) == top
    assert not frames(page)
    assert not faults(page)


def test_a_border_goes_around_the_text_on_a_white_ground() -> None:
    page = own().add_text("HR 0.43\np = 0.01", loc="upper right", border=True)
    page = page._layout_of()
    (frame,) = frames(page)
    for said in ("HR 0.43", "p = 0.01"):
        corners = text_of(page, said).corners
        assert (corners > (frame.x, frame.y)).all()
        assert (corners < (frame.x + frame.w, frame.y + frame.h)).all()
    assert any(b.look["color"] == "white" for b in page.boxes)


def test_a_border_around_a_text_at_a_place_leaves_the_text_there() -> None:
    plain = own().add_text("Low", x=4, y=50, align="left")._layout_of()
    framed = own().add_text("Low", x=4, y=50, align="left", border=True)
    framed = framed._layout_of()
    a, b = text_of(plain, "Low"), text_of(framed, "Low")
    assert (a.x, a.y) == pytest.approx((b.x, b.y))
    assert len(frames(framed)) == 1
    assert not frames(plain)


def test_a_long_text_in_a_corner_gets_more_lines() -> None:
    said = "Hazard ratio 0.43, 95% CI 0.31 to 0.60, stratified by stage and by region"
    plot = own().y_axis(limits=(0, 100)).add_text(said, loc="lower left", border=True)
    page = plot.layout(width=3.5)._layout_of()
    assert not faults(page)
    assert len(texts(page, "data_labels")) > 1


def test_a_text_in_a_corner_stands_in_all_panels_or_in_one() -> None:
    plot = curves(panels="ill")
    every = plot.add_text("n.s.", loc="lower left")._layout_of()
    assert texts(every).count("n.s.") == 2
    one = plot.add_text("n.s.", loc="lower left", panel="yes")._layout_of()
    assert texts(one).count("n.s.") == 1


def test_a_text_in_a_corner_needs_no_axis_of_its_own() -> None:
    lanes = ts.plot.profile(
        VISITS, 1, id="id",
        panels={"One": {"value": "y", "day": "week"},
                "Two": {"value": "x", "day": "week"}},
    )  # fmt: skip
    assert texts(lanes.add_text("a", loc="upper left")._layout_of()).count("a") == 2
    with pytest.raises(InputError, match="own y axis"):
        lanes.add_text("a", loc="upper left", arrow_to=(4, 20))


def test_a_corner_holds_one_thing() -> None:
    plot = curves().add_stats(loc="upper right")
    with pytest.raises(
        InputError, match=r"add_stats\(\) and add_text\('a'\) both stand"
    ):
        plot.add_text("a", loc="upper right")._layout_of()
    with pytest.raises(InputError, match=r"legend\(\) and add_text\('a'\) both stand"):
        curves().legend("lower left").add_text("a", loc="lower left")._layout_of()
    two = own().add_text("a", loc="upper left").add_text("b", loc="upper left")
    with pytest.raises(InputError, match=r"add_text\('a'\) and add_text\('b'\)"):
        two._layout_of()
    # Hidden, or in another panel, it takes no corner.
    curves().add_stats(loc="upper right", visible=False).add_text(
        "a", loc="upper right"
    )._layout_of()
    plot = curves(panels="ill").add_text("a", loc="lower left", panel="yes")
    plot.add_text("b", loc="lower left", panel="no")._layout_of()


def test_a_box_on_the_data_says_so() -> None:
    with pytest.warns(SummaryWarning, match=r"add_text\(\): .*covers.*lines"):
        own().add_text("A long text on the line", loc="upper left")._layout_of()
    with pytest.warns(SummaryWarning, match=r"add_text\(\): .*covers.*lines"):
        own().add_text("on it", x=8, y=48, border=True)._layout_of()
    with pytest.warns(SummaryWarning, match="legend"):
        curves().legend("lower center").add_text(
            "Overall survival, all patients who took a dose", loc="lower left"
        ).layout(width=3.5)._layout_of()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        own().add_text("on it", x=8, y=48)._layout_of()  # as it was


# ---- an arrow


def test_an_arrow_goes_from_the_edge_of_the_text_to_just_before_the_point() -> None:
    plot = own().add_text("Dose reduced", x=9, y=58, arrow_to=(8, 48))
    page = plot._layout_of()
    (arrow,) = arrows(page)
    start = np.array([arrow.x[0], arrow.y[0]])
    tip = np.array([arrow.x[-1], arrow.y[-1]])
    corners = text_of(page, "Dose reduced").corners
    small = np.array([start - 0.5, start + 0.5])
    assert not meets(corners, rectangle(small))
    assert np.hypot(*(np.clip(start, corners.min(0), corners.max(0)) - start)) < 8
    point = np.array([float(v) for v in page.plots[0].at(8, 48)])
    assert 2 < np.hypot(*(tip - point)) < 6


def test_an_arrow_from_a_border_starts_at_the_border() -> None:
    plot = own().y_axis(limits=(0, 100))
    page = plot.add_text("Low", loc="lower left", border=True, arrow_to=(8, 48))
    page = page._layout_of()
    (frame,), (arrow,) = frames(page), arrows(page)
    at_top = arrow.y[0] == pytest.approx(frame.y + frame.h)
    at_right = arrow.x[0] == pytest.approx(frame.x + frame.w)
    assert at_top or at_right


def test_a_place_of_an_arrow_is_a_date_a_visit_or_a_name() -> None:
    dates = pd.DataFrame(
        {"day": pd.to_datetime(["2024-01-01", "2024-02-01", "2024-03-01"]),
         "n": [3, 9, 12]}
    )  # fmt: skip
    plot = ts.plot.Figure(dates, x="day").add_line(y="n")
    plot = plot.add_text("New site", x="2024-01-15", y=11, arrow_to=("2024-02-01", 9))
    assert len(arrows(plot._layout_of())) == 1
    named = VISITS.assign(week="Week " + VISITS["week"].astype(str))
    plot = ts.plot.means(named, "y", x="week", by="arm", id="id")
    plot = plot.add_text("a", x="Week 4", y=24, arrow_to=("Week 8", 26))
    assert len(arrows(plot._layout_of())) == 1
    with pytest.raises(InputError, match="'Week 9' is no place on the x axis"):
        plot.add_text("a", x="Week 4", y=24, arrow_to=("Week 9", 26))


def test_an_arrow_finds_its_row_in_a_forest_plot() -> None:
    rows = pd.DataFrame({
        "who": ["Women", "A name that is so long that it needs two lines or three, "
                         "because it goes on and on", "Men"],
        "hr": [0.6, 0.7, 0.8], "lo": [0.4, 0.5, 0.6], "hi": [0.9, 1.0, 1.2],
    })  # fmt: skip
    plot = ts.plot.forest(
        rows, label="who", estimate="hr", conf_low="lo", conf_high="hi"
    )
    page = plot.add_text("few", x=1.1, y="Women", arrow_to=(0.8, "Men"))._layout_of()
    (arrow,) = arrows(page)
    row = text_of(page, "Men").corners
    assert row[:, 1].min() < arrow.y[-1] < row[:, 1].max() + 4


def test_the_color_of_the_text_is_that_of_the_arrow() -> None:
    plot = own().add_text("a", x=9, y=58, color="#c8553d", arrow_to=(8, 48))
    looks, (arrow,) = plot._looks(), arrows(plot._layout_of())
    assert looks.look("arrows", key=arrow.key)["color"] == "#c8553d"
    thick = plot.arrows(linewidth=2, linestyle="dashed")
    assert thick._looks().look("arrows", key=arrow.key)["linewidth"] == 2
    assert b"stroke-dasharray" in thick._bytes("svg")
    assert b"stroke-dasharray" not in plot._bytes("svg")
    assert b"#c8553d" in plot._bytes("svg").split(b'data-part="arrows"')[1]
    assert not arrows(plot.arrows(visible=False)._layout_of())
    with pytest.raises(InputError, match="arrow_to="):
        own().arrows(color="red")


def test_an_arrow_to_a_point_beyond_the_axis_is_left_out_and_counted() -> None:
    plot = own().x_axis(limits=(0, 10)).add_text("a", x=9, y=58, arrow_to=(12, 47))
    page = plot._layout_of()
    assert "a" in texts(page)
    assert not arrows(page)
    assert any("Outside the range of the axes: 1 arrow" in n for n in page.notes)


def test_a_text_on_its_own_point_has_no_arrow_and_says_so() -> None:
    plot = own().add_text("Dose reduced", x=8, y=48, arrow_to=(8, 48))
    with pytest.warns(SummaryWarning, match="no room for its arrow"):
        assert not arrows(plot._layout_of())


# ---- the statistics


def test_statistics_in_the_plot_can_have_a_border() -> None:
    lung = pd.read_csv(DATA / "lung.csv")
    plot = ts.plot.survival(lung, time="days", event={"died": 1}, by="sex")
    page = plot.add_stats(loc="upper right", border=True)._layout_of()
    assert len(frames(page)) == 1
    assert not faults(page)
    with pytest.raises(InputError, match=r"border= .*loc="):
        plot.add_stats(border=True)
    assert frames(plot.add_stats(loc="upper right").add_stats(border=True)._layout_of())


# ---- errors


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({}, 'loc="upper right"'),
        ({"x": 1}, "x= and y="),
        ({"loc": "upper left", "x": 1, "y": 2}, "not both"),
        ({"loc": "upper left", "y": 2}, "not both"),
        ({"loc": "top"}, r"\.title\(.*\.add_footnote\("),
        ({"loc": "bottom"}, r"\.title\(.*\.add_footnote\("),
        ({"loc": "lines"}, r"\.title\(.*\.add_footnote\("),
        ({"loc": "top right"}, "upper right"),
        ({"loc": (3, 4)}, "from 0 to 1"),
        ({"x": 1, "y": 2, "arrow_to": 5}, r"arrow_to=\(9, 48\)"),
        ({"x": 1, "y": 2, "arrow_to": (5, float("nan"))}, "nan"),
        ({"x": 1, "y": 2, "border": "yes"}, "border= is True or False"),
        ({"x": 1, "y": 2, "arrow": (5, 3)}, "Write arrow_to="),
        ({"x": 1, "y": 2, "arrowprops": {}}, "Write arrow_to="),
        ({"loc": "upper left", "frame": True}, "Write border="),
    ],
)
def test_what_add_text_does_not_take(words: dict[str, Any], says: str) -> None:
    with pytest.raises(InputError, match=says):
        own().add_text("a", **words)


@pytest.mark.parametrize("words", [{"x": 4, "y": 50}, {"loc": "upper left"}])
def test_a_text_needs_letters(words: dict[str, Any]) -> None:
    with pytest.raises(InputError, match="text is empty"):
        own().add_text("", **words)


def test_a_name_at_a_line_keeps_away_from_the_box_in_the_corner() -> None:
    page = (
        curves()
        .add_text("HR 0.43\n(0.2, 0.8)", loc="upper right", border=True)
        ._layout_of()
    )
    names = [t for t in page.texts if t.part == "legend"]
    (box,) = frames(page)
    around = rectangle(np.array([[box.x, box.y], [box.x + box.w, box.y + box.h]]))
    assert names
    assert not [t.line for t in names if meets(around, t.corners)]


def test_a_missing_value_is_no_place() -> None:
    for wrong in (np.nan, [2, np.nan], float("inf")):
        with pytest.raises(InputError, match=r"(nan|inf) is no place on the y axis"):
            own().add_refline(y=wrong)
    with pytest.raises(InputError, match="nan is no place on the x axis"):
        own().add_text("here", x=np.nan, y=2)
    with pytest.raises(InputError, match="nan is no place on the y axis"):
        own().add_shading(y=(1, np.nan))


def test_a_value_named_twice_is_one_line() -> None:
    lines = own().add_refline(y=[3, 2, 2.0, 3])._spec.refs
    assert [r.at for r in lines if r.part == "reflines"] == [(3,), (2,)]
