"""Box plot: the notes stay true when a part is changed, and what is added fits in."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import brightness

rng = np.random.default_rng(4)
ARMS = ["Placebo", "Low Dose", "High Dose"]
VISITS = ["Baseline", "Week 8", "Week 16"]
LAB = pd.DataFrame(
    [
        {
            "id": f"{arm} {i}", "arm": arm, "test": ["ALT", "AST"][i % 2],
            "visit": visit, "alt": float(v), "change": float(v) - 25,
        }
        for a, arm in enumerate(ARMS) for i in range(30) for visit in VISITS
        for v in [round(rng.gamma(3, 6 + a), 1)]
    ]
)  # fmt: skip
SAID = {"id": "id", "by": "arm", "levels": {"arm": ARMS, "visit": VISITS}}


def visits(y="alt", data=LAB, **more):
    return ts.plot.boxplot(data, y, **{"x": "visit", **SAID, **more})


def notes(plot):
    return " ".join(plot.notes)


def drawn(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


# ---- the notes on the symbols


@pytest.mark.parametrize(
    "marker, name",
    [
        ("circle", "Circles"), ("open circle", "Circles"), ("cross", "Crosses"),
        ("x", "Crosses"), ("square", "Squares"), ("triangle down", "Triangles"),
        ("open diamond", "Diamonds"), ("star", "Stars"), ("+", "Plus signs"),
        ("h", "Symbols"),
    ],
)  # fmt: skip
def test_the_note_names_the_symbol_that_is_drawn(marker, name):
    plot = visits().outliers(marker=marker)
    assert f"{name} = values beyond the whiskers." in notes(plot)
    plot = visits().means(marker=marker)
    assert f"{name} = means." in notes(plot)


def test_groups_with_other_symbols_share_one_word():
    plot = visits().outliers(group="Placebo", marker="cross")
    assert "Symbols = values beyond the whiskers." in notes(plot)
    plot = visits().group("Placebo", marker="cross").means()
    assert "Symbols = values beyond the whiskers." in notes(plot)
    assert "Diamonds = means." in notes(plot)
    # Where the other groups are hidden, one symbol is left.
    plot = visits().outliers(group="Placebo", marker="cross")
    plot = plot.group("Low Dose", visible=False).group("High Dose", visible=False)
    assert "Crosses = values beyond the whiskers." in notes(plot)


def test_values_that_are_hidden_are_counted_in_a_note():
    beyond = int(visits().numbers["beyond"].sum())
    assert beyond > 1
    said = f"Not shown: {beyond} values beyond the whiskers."
    assert said in visits().outliers(visible=False).notes
    assert "Not shown" not in notes(visits())
    # Every value is drawn, or the whole group is left out.
    assert "Not shown" not in notes(visits().points().outliers(visible=False))
    assert "Not shown" not in notes(visits(whiskers="min, max").outliers(visible=False))
    found = visits().numbers
    left = int(found.loc[found["group"] != "Placebo", "beyond"].sum())
    plot = visits().outliers(visible=False).group("Placebo", visible=False)
    assert f"Not shown: {left} values" in notes(plot)


# ---- lines


def test_a_change_from_baseline_has_a_line_at_zero():
    def zeros(plot):
        page = plot._layout_of()
        return [
            s for p in page.plots for s in page.strokes
            if s.part == "reflines" and s.y == s.y2
            and abs(s.y - p.bottom - p.high * float(p.y.scale(0))) < 0.1
            and p.left == s.x
        ]  # fmt: skip

    (line,) = zeros(visits("change"))
    assert line.look["linestyle"] == "solid"
    assert not zeros(visits("alt"))  # all values are above it
    assert not zeros(visits("change").reflines(visible=False))
    # Only in the panel that has values on both sides.
    data = LAB.assign(change=LAB["change"].where(LAB["test"] == "ALT", LAB["alt"] + 5))
    plot = visits("change", data, panels="test")
    assert len(zeros(plot)) == 2
    plot = plot.y_axis(shared=False)
    assert len(zeros(plot)) == 1
    assert plot._layout_of().plots[1].y.scale.low > 0
    # The line does not stand in the way of other axes.
    assert not zeros(visits("change").y_axis(limits=(5, None)))


def test_a_line_beyond_the_limits_is_not_drawn_at_the_edge():
    def lines(plot):
        return [s for s in plot._layout_of().strokes if s.part == "reflines"]

    plot = visits().add_refline(y=30, label="Upper limit")
    assert len(lines(plot)) == 1
    plot = plot.y_axis(limits=(0, 20))
    assert not lines(plot)
    assert "Upper limit" not in texts(plot._layout_of())
    assert "1 line" in notes(plot)
    plot = visits().add_shading(y=(30, 40)).y_axis(limits=(0, 20))
    assert not [b for b in plot._layout_of().boxes if b.part == "shading"]
    plot = visits().add_shading(y=(10, 40)).y_axis(limits=(0, 20))
    assert [b for b in plot._layout_of().boxes if b.part == "shading"]
    # On a log axis, 0 lies below all.
    plot = visits("change").y_axis(scale="log", limits=(0.1, None))
    assert not lines(plot)
    plot = plot.add_shading(y=(0, 5))
    (box,) = [b for b in plot._layout_of().boxes if b.part == "shading"]
    (only,) = plot._layout_of().plots
    assert box.y == only.bottom and 0 < box.h < only.high


# ---- symbols and points


def test_an_open_symbol_has_the_color_of_its_group():
    from matplotlib.colors import to_hex

    axes = []
    plot = visits().points(marker="open square").customize(lambda f, a: axes.append(a))
    colors = {m.own["color"].lower() for m in drawn(plot, "points")}
    plot._bytes("png")
    dots = [x for x in axes[0].lines if x.get_marker() == "s"]
    assert len(colors) == 3
    assert {to_hex(x.get_markeredgecolor()) for x in dots} == colors
    assert {x.get_markerfacecolor() for x in dots} == {"white"}


@pytest.mark.parametrize("marker", [None, "circle", "open square", "x"])
@pytest.mark.parametrize("color", ["white", "ivory", "none"])
def test_a_white_group_keeps_its_outliers(color, marker):
    """Before, a white circle stood on white paper, and no note said so."""
    from matplotlib.colors import to_hex, to_rgba

    axes = []
    plot = visits().group("Placebo", color=color).customize(lambda f, a: axes.append(a))
    plot = plot.outliers(marker=marker) if marker else plot
    (mark,) = [m for m in drawn(plot, "outliers") if m.group == "Placebo"]
    plot._bytes("png")
    dots = [x for x in axes[0].lines if [*x.get_ydata()] == [*mark.y]]
    assert len(mark.y) and len(dots) == 1
    edge = to_rgba(dots[0].get_markeredgecolor())
    assert edge[3] == 1 and brightness(to_hex(edge)) < 0.5
    assert dots[0].get_markeredgewidth() >= 0.5
    others = {m.own["color"] for m in drawn(plot, "outliers") if m.group != "Placebo"}
    assert {to_hex(x.get_markeredgecolor()) for x in axes[0].lines} >= {
        c.lower() for c in others
    }


def test_points_of_the_user_stand_at_the_boxes_of_their_group():
    high = LAB[(LAB["alt"] > 30) & (LAB["visit"] != "Week 8")]
    plot = visits().outliers(visible=False).add_points(high, y="alt", marker="cross")
    boxes = {m.group: ((m.x + m.x2) / 2).round(6) for m in drawn(plot, "boxes")}
    added = [m for m in drawn(plot, "points") if m.key]
    assert {m.group for m in added} == {*ARMS} and len(added) == 3
    for mark in added:
        assert set(np.unique(mark.x).round(6)) == set(boxes[mark.group][[0, 2]])
    # In the numbers they are at their visit.
    new = plot.numbers[plot.numbers["y"].notna()]
    assert len(new) == len(high) and set(new["x"]) == {"Baseline", "Week 16"}


def test_points_without_a_group_stand_in_the_middle_of_their_place():
    limit = pd.DataFrame({"visit": ["Week 8"], "limit": [40]})
    plot = visits().add_points(limit, y="limit", label="Limit")
    (mark,) = [m for m in drawn(plot, "points") if m.key]
    assert mark.x.tolist() == [1.0]
    assert "Limit" in texts(plot._layout_of())


def test_points_of_all_groups_can_have_one_name_in_the_legend():
    high = LAB[LAB["alt"] > 30]
    plot = visits().add_points(high, y="alt", label="Above 30", marker="cross")
    legend = [k.entry for k in plot._layout_of().keys]
    assert [e.label for e in legend] == [*ARMS, "Above 30"]
    assert not legend[-1].group


def test_points_in_a_figure_with_one_box_for_each_group():
    first = LAB[LAB["visit"] == "Baseline"]
    plot = ts.plot.boxplot(first, "alt", by="arm", levels={"arm": ARMS})
    plot = plot.add_points(first[first["alt"] > 30], y="alt")
    marks = [m for m in drawn(plot, "points") if m.key]
    assert {float(v) for m in marks for v in m.x} <= {0.0, 1.0, 2.0}
    assert not plot._layout_of().keys


def test_points_in_a_figure_with_only_one_box():
    first = LAB[(LAB["visit"] == "Baseline") & (LAB["arm"] == "Placebo")]
    plot = ts.plot.boxplot(first, "alt").add_points(first.head(3), y="alt")
    (mark,) = [m for m in drawn(plot, "points") if m.key]
    assert mark.x.tolist() == [0, 0, 0]


def test_an_unknown_group_of_the_added_points_is_named():
    other = pd.DataFrame({"visit": ["Week 8"], "arm": ["Drug"], "alt": [30.0]})
    with pytest.raises(InputError, match=r"'Drug', which is no group .*Low Dose"):
        visits().add_points(other, y="alt")


def test_added_points_do_not_bring_out_the_hidden_values():
    high = LAB[LAB["alt"] > 30]
    plot = visits().add_points(high, y="alt")
    assert all(m.key for m in drawn(plot, "points"))
    assert drawn(plot, "outliers")
    assert "Points = " not in notes(plot)
    assert "Circles = values beyond" in notes(plot)
    assert any(not m.key for m in drawn(plot.points(), "points"))
    assert "Points = individual values." in notes(plot.points())


def test_the_name_of_a_label_stands_in_the_legend_also_alone():
    first = LAB[LAB["visit"] == "Baseline"]
    plot = ts.plot.boxplot(first, "alt", by="arm")
    assert not plot._layout_of().keys
    high = first[first["alt"] > 30]
    plot = plot.add_points(high, y="alt", label="Above 30")
    assert [k.entry.label for k in plot._layout_of().keys] == ["Above 30"]


def test_shading_from_visit_to_visit_covers_their_boxes():
    def shaded(**words):
        page = visits().add_shading(**words)._layout_of()
        (box,), (plot,) = [b for b in page.boxes if b.part == "shading"], page.plots
        return [
            round(float(v), 6)
            for v in ((box.x - plot.left) / plot.wide,
                      (box.x + box.w - plot.left) / plot.wide)
        ]  # fmt: skip

    third = round(1 / 3, 6)
    assert shaded(x=("Week 8", "Week 16")) == [third, 1]
    assert shaded(x=("Week 8", "Week 8")) == [third, round(2 / 3, 6)]
    assert shaded(x=("Week 16", "Week 8")) == [third, 1]
    assert shaded(x=(0, 1)) == [round(1 / 6, 6), 0.5]  # numbers are places


# ---- the numbers below


def below(plot, part="axis_table"):
    """The numbers under the axis: text, middle, height."""
    from tabsummary.plot._measure import plain, width

    page = plot._layout_of()
    return [
        (plain(t.line), t.x + width(t.line, t.font) / 2, round(t.y, 3))
        for t in page.texts if t.part == part
    ]  # fmt: skip


def test_each_number_can_stand_right_below_its_box():
    plot = visits().axis_table("n", "median", beside=True)
    page = plot._layout_of()
    found = below(plot)
    assert faults(page) == []
    assert [t for t, *_ in found if not t[:1].isdigit()] == [
        "Number of subjects", "Median",
    ]  # fmt: skip
    assert len({y for _, _, y in found}) == 2
    (only,) = page.plots
    middles = sorted(
        float(only.at((a + b) / 2, 0)[0])
        for m in drawn(plot, "boxes") for a, b in zip(m.x, m.x2, strict=True)
    )  # fmt: skip
    line = max(y for _, _, y in found)
    first = sorted(x for t, x, y in found if y == line and t[:1].isdigit())
    assert first == pytest.approx(middles, abs=0.3)
    numbers = plot.numbers.set_index(["x", "group"])["n"]
    order = [str(numbers[v, g]) for v in VISITS for g in ARMS]
    row = sorted((x, t) for t, x, y in found if y == line and t[:1].isdigit())
    assert [t for _, t in row] == order


def test_numbers_beside_need_groups_side_by_side():
    first = LAB[LAB["visit"] == "Baseline"]
    with pytest.raises(InputError, match=r"beside=True.*by=.*x="):
        ts.plot.boxplot(first, "alt", by="arm").axis_table(beside=True)


def test_every_statistic_of_the_tables_can_stand_below():
    plot = visits().axis_table("geometric mean", "mean (sd)", "p5, p95")
    said = [t for t, *_ in below(plot)]
    assert {"Geometric mean", "Mean (SD)", "P5, P95"} <= {*said}
    values = LAB.loc[(LAB["arm"] == "Placebo") & (LAB["visit"] == "Baseline"), "alt"]
    assert any(t.startswith(f"{np.exp(np.log(values).mean()):.1f}") for t in said)
    with pytest.raises(InputError, match="Did you mean 'median'"):
        visits().axis_table("medain")
