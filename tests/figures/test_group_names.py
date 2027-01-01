"""The names of the groups: in a legend, or at their lines on request."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import SummaryWarning
from tabsummary.plot._layout import path_of
from tabsummary.plot._measure import plain

WEEKS = [0, 2, 4, 8, 12]


def data(**lines):
    """One line for each group, from the value at the first to that at the last week."""
    return pd.DataFrame(
        [
            {"week": w, "arm": name.replace("_", " "), "y": a + (b - a) * w / 12}
            for name, (a, b) in lines.items()
            for w in WEEKS
        ]
    )


def figure(marker=False, panels=None, **lines):
    frame = data(**lines)
    if panels:
        frame = pd.concat([frame.assign(sex=p) for p in panels])
    more = {"panels": "sex"} if panels else {}
    start = ts.plot.Figure(frame, x="week", by="arm", **more)
    return start.add_line(y="y", marker=marker)


FAR = {"Drug": (50, 80), "Placebo": (50, 40)}


def names(page):
    """The names in the plots, not those of a legend below."""
    low = min(p.bottom for p in page.plots)
    return [t for t in page.texts if t.part == "legend" and t.y > low]


def shortest(a, b):
    """From the rectangle ``a`` to the nearest of the points ``b``, in points."""
    gap = np.clip(b, a.min(axis=0), a.max(axis=0)) - b
    return float(np.hypot(*gap.T).min())


@pytest.mark.parametrize("marker", [False, True])
def test_two_names_with_room_stand_at_their_lines(marker):
    page = figure(marker=marker, **FAR).legend("lines")._layout_of()
    assert sorted(plain(t.line) for t in names(page)) == ["Drug", "Placebo"]
    assert not page.keys and not faults(page)
    plot = page.plots[0]
    paths = {m.group: path_of(plot, m) for m in plot.marks if m.part == "lines"}
    dots = [path_of(plot, m) for m in plot.marks if m.part == "points"]
    assert len(dots) == 2 * marker
    for name in names(page):
        near = {g: shortest(name.corners, at) for g, at in paths.items()}
        own = near.pop(plain(name.line))
        assert 1.9 < own < min(near.values()) and min(near.values()) >= 8
        # The symbols have a radius of 3.5 points and may not touch a letter.
        assert all(shortest(name.corners, at) > 4.5 for at in dots)


def test_a_name_has_the_color_of_its_line():
    plot = figure(**FAR).group("Placebo", color="#884400")
    page = plot.legend("lines")._layout_of()
    colors = {plain(t.line): t.font.color for t in names(page)}
    assert colors["Placebo"] == "#884400" != colors["Drug"]


CLOSE = {"Drug": (50, 50.2), "Placebo": (50.1, 50.3), "Far": (0, 100)}
CROWD = {f"Site_{k}": (50 + k % 3 / 9, 50 + k / 40) for k in range(8)} | {
    "Far": (0, 100)
}


@pytest.mark.parametrize(
    "plot",
    [
        figure(**FAR),
        figure(**CLOSE).legend("lines"),
        figure(**CROWD).legend("lines"),
        figure(marker=True, **FAR).lines(group="Drug", visible=False).legend("lines"),
    ],
    ids=["not asked", "close", "many", "no line"],
)
def test_otherwise_there_is_a_legend_and_no_name_twice(plot):
    page = plot._layout_of()
    groups = {k.entry.group for k in page.keys}
    assert len(groups) > 1 and not names(page) and not faults(page)
    assert len(texts(page, "legend")) == len({*texts(page, "legend")})


def test_the_choice_is_no_warning(recwarn):
    figure(**CROWD).legend("lines")._layout_of()
    assert not [str(w.message) for w in recwarn]


def samples(plot, page):
    """The parts and the looks of each sample in the legend."""
    looks = plot._looks()
    return {
        e.group: {
            part: looks.look(part, e.group, key=e.key, own=e.own)
            for part in (e.part, e.sign)
            if part
        }
        for e in (k.entry for k in page.keys)
    }


DRAWN = {
    "lines": ("color", "linewidth", "linestyle"),
    "points": ("color", "marker", "markersize"),
}


def test_a_sample_shows_the_line_and_its_symbol():
    """``marker=True`` gave all groups the same symbol, and the legend had none."""
    plot = figure(marker=True, **FAR).legend("bottom")
    page = plot._layout_of()
    seen = samples(plot, page)
    assert {*seen["Drug"]} == {"lines", "points"}
    assert seen["Drug"]["points"]["marker"] != seen["Placebo"]["points"]["marker"]
    for m in page.plots[0].marks:
        look = plot._looks().look(m.part, m.group, key=m.key, own=m.own)
        sample = seen[m.group][m.part]
        for word in DRAWN[m.part]:
            assert look.get(word) == sample.get(word), (m.group, m.part, word)


def test_lines_and_points_of_one_group_have_one_name():
    frame = data(**FAR)
    plot = ts.plot.Figure(frame, x="week", by="arm").add_line(y="y")
    plot = plot.add_points(frame, y="y", x="week", by="arm").legend("bottom")
    page = plot._layout_of()
    assert sorted(k.entry.group for k in page.keys) == ["Drug", "Placebo"]
    assert {*samples(plot, page)["Drug"]} == {"lines", "points"}


def test_a_group_with_hidden_line_is_still_named():
    """Its symbols stayed in the plot, and nothing said whose they are."""
    plot = figure(marker=True, **FAR).lines(group="Drug", visible=False)
    page = plot._layout_of()
    assert {*samples(plot, page)["Drug"]} == {"points"}
    assert {*samples(plot, page)["Placebo"]} == {"lines", "points"}
    page = plot.points(group="Drug", visible=False)._layout_of()
    assert "Drug" not in texts(page)
    plot = figure(marker=True, **FAR).points(group="Drug", visible=False)
    page = plot.legend("bottom")._layout_of()
    assert {*samples(plot, page)["Drug"]} == {"lines"}


@pytest.mark.parametrize("loc", ["bottom", "lines"])
def test_the_color_of_one_added_line_is_that_of_its_name(loc):
    """The sample in the legend had the color of the group."""
    frame = pd.DataFrame({"week": WEEKS, "y": 60.0, "low": 40.0})
    plot = (
        ts.plot.Figure(frame, x="week")
        .add_line(y="y", label="Mean", color="#aa0000", linestyle="dashed")
        .add_line(y="low", label="Limit")
        .legend(loc)
    )
    page = plot._layout_of()
    if loc == "lines":
        colors = {plain(t.line): t.font.color for t in names(page)}
    else:
        assert samples(plot, page)["Mean"]["lines"]["linestyle"] == "dashed"
        svg = {k.entry.group: k for k in page.keys}
        assert svg["Mean"].entry.key == page.plots[0].marks[0].key
        colors = {g: v["lines"]["color"] for g, v in samples(plot, page).items()}
    assert colors["Mean"] == "#aa0000" != colors["Limit"]


def test_one_group_needs_no_name():
    page = figure(Drug=(50, 80))._layout_of()
    assert not page.keys and not texts(page, "legend")


def test_every_panel_names_its_lines():
    page = figure(panels=["Women", "Men"], **FAR).legend("lines")._layout_of()
    assert len(names(page)) == 4 and not page.keys
    frame = pd.concat(
        [data(**FAR).assign(sex="Women"), data(Drug=(50, 51)).assign(sex="Men")]
    )
    page = ts.plot.Figure(frame, x="week", by="arm", panels="sex").add_line(y="y")
    page = page.legend("lines")._layout_of()
    assert len(names(page)) == 3 and not page.keys


def stroke(line):
    t = np.linspace(0, 1, 300)[:, None]
    a, b = np.array([[line.x, line.y]]), np.array([[line.x2, line.y2]])
    return a * (1 - t) + b * t


@pytest.mark.parametrize("x", [10.6, 11, 11.4, 11.8, 12])
def test_a_name_does_not_touch_a_line_at_a_value(x):
    """The name stood on the line of the primary analysis."""
    page = figure(**FAR).add_refline(x=x).legend("lines")._layout_of()
    (line,) = (s for s in page.strokes if s.part == "reflines")
    assert len(names(page)) == 2
    for name in names(page):
        assert shortest(name.corners, stroke(line)) >= 1.9, plain(name.line)


@pytest.mark.parametrize(("many", "size"), [(13, 5), (25, 5), (40, 5), (9, 14)])
def test_a_name_does_not_touch_a_symbol(many, size):
    """With many visits the symbols stand closer than the letters of a name."""
    week = np.linspace(0, 12, many)
    frame = pd.concat(
        pd.DataFrame({"week": week, "arm": g, "y": 50 + k * week + np.sin(week)})
        for g, k in (("Drug", 3), ("Placebo", -2))
    )
    plot = ts.plot.Figure(frame, x="week", by="arm").add_line(y="y", marker=True)
    page = plot.points(markersize=size).legend("lines")._layout_of()
    assert len(names(page)) == 2
    dots = [path_of(page.plots[0], m) for m in page.plots[0].marks
            if m.part == "points"]  # fmt: skip
    for name in names(page):
        assert min(shortest(name.corners, at) for at in dots) >= size / 2 + 1.8, plain(
            name.line
        )


def test_what_a_symbol_means_stays_in_the_figure():
    people = pd.DataFrame(
        {
            "months": [2, 3, 4, 5, 9, 3, 26, 28, 30, 32],
            "died": [1, 1, 1, 1, 0, 1, 0, 0, 0, 0],
            "arm": ["Placebo"] * 5 + ["Drug"] * 5,
        }
    )
    plot = ts.plot.survival(people, time="months", event={"died": 1}, by="arm")
    page = plot.legend("lines")._layout_of()
    said = {plain(t.line) for t in names(page)} - {"Censored"}
    assert sorted(said) == ["Drug", "Placebo"]
    assert "Censored" in " ".join(texts(page))
    assert {k.entry.group for k in page.keys} == {""}


def test_a_title_has_no_place_at_the_lines():
    with pytest.warns(SummaryWarning, match="names at the lines have no title"):
        figure(**FAR).legend("lines", title="Treatment")._layout_of()


def test_the_name_of_a_column_is_no_title():
    """Nobody asked for "arm" above the names. A label is one."""
    assert "arm" not in texts(figure(**FAR)._layout_of())
    plot = ts.plot.Figure(
        data(**FAR), x="week", by="arm", labels={"arm": "Treatment"}
    ).add_line(y="y")
    assert "Treatment" in texts(plot._layout_of(), "legend")
