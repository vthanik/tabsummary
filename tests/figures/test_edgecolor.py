"""The outline of filled parts: its color, a light fill, a pattern and the legend.

What no test here sees: whether a color goes well with another. Look at the pictures.
"""

from __future__ import annotations

from itertools import product
from typing import Any

import pandas as pd
import pytest
from matplotlib.colors import to_hex
from test_group_words import EVERY, FIGURES, PEOPLE

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import EDGE, brightness
from tabsummary.plot._layout import Key
from tabsummary.plot._paint import drawn
from tabsummary.plot._spec import Mark

FILLED = ("bars", "inner_bars", "boxes", "areas", "cells")
MANY = pd.DataFrame(
    {"id": range(90), "arm": ["Placebo", "Drug"] * 45,
     "change": [float(i - 45) for i in range(90)],
     "x": [None if i % 3 else i for i in range(90)]}
)  # fmt: skip


def white_bars() -> Any:
    return ts.plot.waterfall(MANY, "change", id="id", by="arm")


def pieces(plot: Any, part: str) -> list[tuple[Any, Any]]:
    """What is drawn for a part: its mark or its key in the legend, and the artist."""
    out = []
    for page in plot._pages():
        painter = drawn(page._layout_of(), page._looks())
        named = {a.get_gid(): a for a in painter.figure.findobj() if a.get_gid()}
        for name, (thing, _) in painter.pieces.items():
            mine = thing.entry.part if isinstance(thing, Key) else (
                thing.part if isinstance(thing, Mark) else "")  # fmt: skip
            if mine == part and name in named:
                out.append((thing, named[name]))
    return out


def fills(plot: Any, part: str) -> list[tuple[str, str, float]]:
    """The color, the outline and its width of each area of a part."""
    out = []
    for _, a in pieces(plot, part):
        if hasattr(a, "get_facecolor") and not hasattr(a, "get_markerfacecolor"):
            face, edge, wide = a.get_facecolor(), a.get_edgecolor(), a.get_linewidth()
            if getattr(face, "ndim", 1) == 2:  # the area below a curve
                face, edge = face[0], edge[0] if len(edge) else (0, 0, 0, 0)
                wide = wide[0]
            if len(face) == 4:
                shown = edge[3] > 0 and wide > 0
                out.append((to_hex(face), to_hex(edge) if shown else "none", wide))
    return out


def having(part: str) -> list[str]:
    out = []
    for name in EVERY:
        plot = EVERY[name]()
        if part in plot._spec.parts and fills(plot, part):
            out.append(name)
    return out


CASES = [(part, name) for part in FILLED for name in having(part)]


@pytest.mark.parametrize(("part", "name"), CASES)
def test_a_white_area_has_a_dark_outline_in_every_figure(part, name):
    plot = EVERY[name]()
    try:
        white = getattr(plot, part)(color="white")
    except InputError:  # its cells have several colors, see below
        assert name in ("heatmap", "missing")
        return
    if name == "venn":  # the line lies over all circles
        lines = [a.get_color() for m, a in pieces(white, part) if m.shape == "line"]
        assert lines and all(brightness(to_hex(c)) < 0.5 for c in lines)
        return
    found = [f for f in fills(white, part) if f[0] == "#ffffff"]
    assert found
    for _, edge, wide in found:
        assert edge != "none" and brightness(edge) < 0.5 and wide > 0
    bare = getattr(white, part)(edgecolor="none")
    assert {edge for _, edge, _ in fills(bare, part)} == {"none"}


def test_cases_hold_every_part():
    assert {part for part, _ in CASES} == {*FILLED}
    assert {"waterfall", "missing", "venn", "sunburst", "sankey"} <= {
        name for _, name in CASES
    }


@pytest.mark.parametrize("color", ["white", "ivory", "#f2f2f2"])
def test_a_waterfall_of_many_white_bars_can_be_seen(color):
    plot = white_bars()
    assert {edge for _, edge, _ in fills(plot, "bars") if edge != EDGE.lower()}
    one = plot.group("Placebo", color=color)
    found = {f for f in fills(one, "bars") if f[0] == to_hex(color)}
    assert found == {(to_hex(color), to_hex(EDGE), 0.5)}


@pytest.mark.parametrize("group", ["Value", "No value"])
def test_white_cells_of_missing_values_can_be_seen(group):
    plot = EVERY["missing"]().cells(color="white", group=group)
    found = {f for f in fills(plot, "cells") if f[0] == "#ffffff"}
    assert {edge for _, edge, _ in found} == {to_hex(EDGE)}


def test_a_dark_fill_keeps_the_look_of_the_package():
    plot = white_bars().group("Placebo", color="black")
    mark = {f for f in fills(plot, "bars") if f[0] == "#000000" and f[2] != 0.5}
    assert {edge for _, edge, _ in mark} == {"none"}  # the key in the legend has one


def test_the_outline_of_one_group_and_its_key_in_the_legend():
    plot = FIGURES["waterfall"]().group("Arm B", edgecolor="#ff0000")
    for group, thing in product(["Arm A", "Arm B"], [Mark, Key]):
        found = {
            to_hex(a.get_edgecolor())
            for what, a in pieces(plot, "bars")
            if isinstance(what, thing)
            and (what.entry.group if isinstance(what, Key) else what.group) == group
        }
        assert found, (group, thing)
        assert ("#ff0000" in found) is (group == "Arm B")
        assert len(found) == 1


def test_an_outline_has_a_width_also_where_the_figure_draws_none():
    plot = white_bars().bars(edgecolor="red")
    assert {(e, w > 0) for _, e, w in fills(plot, "bars")} == {("#ff0000", True)}


def test_a_pattern_keeps_its_own_color():
    plain = FIGURES["boxplot"]().boxes(hatch="//")
    red = plain.boxes(edgecolor="red")

    def lines(plot: Any) -> list[Any]:
        return [to_hex(a._hatch_color) for _, a in pieces(plot, "boxes")]

    assert lines(plain) == lines(red)
    assert {e for _, e, _ in fills(red, "boxes")} == {"#ff0000"}


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda p: p.boxes(edgecolor="red", linewidth=0), "Write one of the two"),
        (lambda p: p.group("Arm A", edgecolor="red", linewidth=0), "one of the two"),
        (lambda p: p.boxes(edgecolor=3), "3 is not a color"),
        (lambda p: p.boxes(edgecolor="reddish"), "reddish"),
        (lambda p: p.boxes(outline="red"), "edgecolor="),
        (lambda p: p.group("Arm A", ec="red"), "edgecolor="),
    ],
)
def test_errors(call, says):
    with pytest.raises((InputError, TypeError), match=says):
        call(FIGURES["boxplot"]())


def test_an_outline_needs_areas():
    with pytest.raises(InputError, match=r"no areas to fill\. edgecolor="):
        FIGURES["means"]().group("Arm A", edgecolor="red")


def test_no_outline_is_asked_for_twice():
    plot = FIGURES["boxplot"]().boxes(edgecolor="none", linewidth=0)
    assert {e for _, e, _ in fills(plot, "boxes")} == {"none"}


def test_a_theme_has_outlines():
    theme = ts.plot.Theme().bars(edgecolor="red").group("Arm A", edgecolor="blue")
    plot = ts.plot.waterfall(PEOPLE, "change", id="id", by="arm").theme(theme)
    assert {e for _, e, _ in fills(plot, "bars")} == {"#ff0000", "#0000ff"}
