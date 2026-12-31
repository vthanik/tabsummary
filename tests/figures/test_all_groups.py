"""``.groups()``: one list of colors, line styles, symbols or patterns for all groups.

What no test here sees: a list for a figure that has other groups on a second page.
"""

from __future__ import annotations

import warnings
from typing import Any

import pandas as pd
import polars as pl
import pytest
from matplotlib.colors import to_hex
from test_edgecolor import MANY, fills, white_bars
from test_group_words import EVERY, FIGURES, PEOPLE, picture

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._parts import PARTS

THREE = ["#111111", "#ff0000", "#0000ff"]
ALONE = {"flow", "forest", "missing"}
"""Their colors have a meaning of their own, so the list of a theme is not for them."""
WITH_GROUPS = [name for name in EVERY if any(EVERY[name]()._groups())]


def colors(plot: Any) -> dict[str, set[str]]:
    """The color of each group, in the marks and in the legend."""
    looks, page = plot._looks(), plot._layout_of()
    out: dict[str, set[str]] = {}
    marks = [m for p in page.plots for m in p.marks]
    keys = [k.entry for k in page.keys]
    for m in [*marks, *keys]:
        if m.group and "color" in (m.own or {}) and "tint" not in m.own:
            if m.part in PARTS and m.own["color"] != "#1A1A1A":
                look = looks.look(m.part, m.group, own=m.own)
                out.setdefault(m.group, set()).add(to_hex(look["color"]))
    return out


def words_of(plot: Any, group: str) -> dict[str, Any]:
    return plot._looks().words("group", group)


@pytest.mark.parametrize("name", WITH_GROUPS)
def test_a_list_is_the_same_as_a_call_for_each_group(name):
    plot = EVERY[name]()
    names = plot._groups()
    some = [f"#{40 + 20 * i:02x}{200 - 20 * i:02x}80" for i in range(len(names))]
    one_by_one = plot
    for group, color in zip(names, some, strict=True):
        one_by_one = one_by_one.group(group, color=color)
    together = plot.groups(colors=some)
    assert picture(together) == picture(one_by_one) != picture(plot)


@pytest.mark.parametrize("name", WITH_GROUPS)
def test_the_order_is_that_of_the_legend(name):
    plot = EVERY[name]()
    keys = [e.group for e in plot._spec.entries if e.group and e.part != "marks"]
    assert keys == [g for g in plot._groups() if g in keys]


@pytest.mark.parametrize("name", [n for n in EVERY if n not in WITH_GROUPS])
def test_a_figure_without_groups(name):
    with pytest.raises(InputError, match=r"groups\(\): this figure has no groups"):
        EVERY[name]().groups(colors=["black"])


def test_every_word():
    plot = FIGURES["means"]()
    new = plot.groups(
        colors=THREE, linestyles=["solid", (8, 2), "dotted"],
        markers=["circle", "open square", "triangle"],
    )  # fmt: skip
    assert words_of(new, "Arm B") == {
        "color": "#ff0000", "linestyle": (8, 2), "marker": "open s",
    }  # fmt: skip
    hatched = FIGURES["boxplot"]().groups(hatches=["//", "xx", ".."])
    assert words_of(hatched, "Arm C") == {"hatch": ".."}
    assert picture(hatched) != picture(FIGURES["boxplot"]())


@pytest.mark.parametrize("first", [True, False])
def test_the_word_for_one_group_wins_wherever_it_stands(first):
    plot = FIGURES["means"]()
    if first:
        plot = plot.group("Arm B", color="green", linewidth=3).groups(colors=THREE)
    else:
        plot = plot.groups(colors=THREE).group("Arm B", color="green", linewidth=3)
    assert colors(plot)["Arm A"] == {"#111111"}
    assert colors(plot)["Arm B"] == {to_hex("green")}
    assert colors(plot)["Arm C"] == {"#0000ff"}


def test_the_last_list_wins():
    plot = FIGURES["means"]().groups(colors=["red"] * 3).groups(colors=THREE)
    assert colors(plot)["Arm A"] == {"#111111"}


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda p: p.groups(colors=["black", "gray"]),
         r"colors= has 2 .*3 groups: 'Arm A', 'Arm B', 'Arm C'"),
        (lambda p: p.groups(colors=["black"] * 4), "colors= has 4 .*3 groups"),
        (lambda p: p.groups(color=["black"] * 3), r'colors=\["black", "gray"\]'),
        (lambda p: p.groups(marker="circle"), r'\.group\("Placebo", marker="circle"\)'),
        (lambda p: p.group(color=THREE), r'\.groups\(colors=\["black", "gray"\]\)'),
        (lambda p: p.group("Arm A", color=THREE), r"\.groups\(colors="),
        (lambda p: p.group("Arm A", linestyle=["solid", "dashed"]),
         r"\.groups\(linestyles="),
        (lambda p: p.group("Arm A", marker=["circle", "x"]), r"\.groups\(markers="),
        (lambda p: p.groups(colors="black"), "colors= is a list"),
        (lambda p: p.groups(colors={"Arm A": "red"}), r'\.group\("Placebo", color='),
        (lambda p: p.groups(colors=[]), "colors= is a list"),
        (lambda p: p.groups(colors=["black", "grayish", "red"]), "'grayish' is not a"),
        (lambda p: p.groups(linestyles=["solid", "dahsed", "dotted"]), "'dashed'"),
        (lambda p: p.groups(hatches=["//", "xx", ""]), "no areas to fill. hatches="),
        (lambda p: p.groups(THREE), "colors="),
        (lambda p: p.groups(), "colors="),
        (lambda p: p.palette(THREE), r'\.groups\(colors=\["black", "gray"\]\)'),
    ],
)  # fmt: skip
def test_errors_name_the_other_form(call, says):
    with pytest.raises((InputError, AttributeError), match=says):
        call(FIGURES["means"]())


def test_a_line_style_of_your_own_is_no_list():
    plot = FIGURES["means"]().group("Arm A", linestyle=[8, 2])
    assert words_of(plot, "Arm A") == {"linestyle": (8, 2)}


# ---- in a theme


def quiet(call: Any) -> Any:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return call()


def test_a_theme_with_as_many_colors():
    theme = ts.plot.Theme().groups(colors=THREE)
    plot = quiet(lambda: FIGURES["means"]().theme(theme))
    assert colors(plot) == colors(FIGURES["means"]().groups(colors=THREE))


def test_more_colors_of_a_theme_wait():
    theme = ts.plot.Theme().groups(colors=[*THREE, "green", "orange"])
    plot = quiet(lambda: FIGURES["means"]().theme(theme))
    assert colors(plot)["Arm C"] == {"#0000ff"}


def test_a_group_without_a_color_of_the_theme_keeps_its_own():
    theme = ts.plot.Theme().groups(colors=["black"], markers=["circle", "square"])
    with pytest.warns(SummaryWarning) as told:
        plot = FIGURES["means"]().theme(theme)
    assert len(told) == 1
    assert "'Arm B', 'Arm C'" in str(told[0].message)
    before = colors(FIGURES["means"]())
    assert colors(plot) == before | {"Arm A": {"#000000"}}


def test_no_warning_for_a_group_that_the_theme_names():
    theme = (
        ts.plot.Theme()
        .groups(colors=["black", "red"])
        .group("Arm C", color="gray")
    )  # fmt: skip
    plot = quiet(lambda: FIGURES["means"]().theme(theme))
    assert colors(plot)["Arm C"] == {to_hex("gray")}


def test_a_name_in_a_theme_wins_over_its_list():
    theme = ts.plot.Theme().group("Arm A", color="gray").groups(colors=THREE)
    plot = FIGURES["means"]().theme(theme)
    assert colors(plot)["Arm A"] == {to_hex("gray")}


def test_the_figure_wins_over_the_theme():
    theme = ts.plot.Theme().groups(colors=THREE)
    plot = FIGURES["means"]().group("Arm A", color="green").theme(theme)
    assert colors(plot)["Arm A"] == {to_hex("green")}
    assert colors(plot)["Arm B"] == {"#ff0000"}


@pytest.mark.parametrize("name", sorted(ALONE))
def test_a_theme_leaves_figures_whose_colors_mean_something(name):
    theme = ts.plot.Theme().groups(colors=["black"])
    plot = quiet(lambda: EVERY[name]().theme(theme))
    assert picture(plot) == picture(EVERY[name]())


@pytest.mark.parametrize(
    "levels", [["CR", "PR", "SD", "PD"], ["Mild", "Moderate", "Severe"]]
)
def test_response_and_severity_keep_their_colors_in_a_theme(levels):
    data = PEOPLE.assign(kind=[levels[i % len(levels)] for i in range(len(PEOPLE))])
    plot = ts.plot.waterfall(data, "change", id="id", by="kind")
    theme = ts.plot.Theme().groups(colors=["black", "gray"])
    assert picture(quiet(lambda: plot.theme(theme))) == picture(plot)
    own = plot.groups(colors=[*THREE, "#00ff00"][: len(levels)])
    assert colors(own)[levels[0]] == {"#111111"}


def test_the_theme_of_a_study_and_of_a_table():
    theme = ts.plot.Theme().groups(colors=THREE, hatches=["", "//", "xx"])
    study = ts.subject_data(PEOPLE, id="id", by="arm").plot_theme(theme)
    plot = quiet(lambda: study.plot.boxplot("y"))
    assert colors(plot)["Arm B"] == {"#ff0000"}
    short = ts.subject_data(PEOPLE, id="id", by="arm").plot_theme(
        ts.plot.Theme().groups(colors=["black"])
    )
    with pytest.warns(SummaryWarning, match="'Arm B', 'Arm C'") as told:
        short.plot.boxplot("y")
    assert len(told) == 1


def test_a_theme_that_does_not_fit_has_no_effect_and_no_error():
    theme = ts.plot.Theme().groups(hatches=["//"])
    for name in ("means", "heatmap", "upset"):  # no areas, no groups
        plot = quiet(lambda name=name: EVERY[name]().theme(theme))
        assert picture(plot) == picture(EVERY[name]())


def test_the_help_warns_about_the_order():
    assert "order" in ts.plot.Theme.groups.__doc__
    assert '.group("Placebo", color=' in ts.plot.Theme.groups.__doc__


# ---- unusual data


def test_nine_groups_one_group_and_polars():
    nine = PEOPLE.assign(arm=[f"Group {i % 9}" for i in range(len(PEOPLE))])
    some = [f"#0000{16 * i:02x}" for i in range(1, 10)]
    plot = ts.plot.means(pl.from_pandas(nine), "y", x="stage", by="arm", id="id")
    assert colors(plot.groups(colors=some))["Group 8"] == {some[8]}
    one = ts.plot.means(PEOPLE.assign(arm="All"), "y", x="stage", by="arm", id="id")
    assert colors(one.groups(colors=["red"]))["All"] == {"#ff0000"}


def test_a_group_that_is_missing_in_a_panel():
    data = MANY.assign(half=["one" if i < 40 else "two" for i in range(90)])
    data = data[(data["half"] == "one") | (data["arm"] == "Drug")]
    plot = ts.plot.waterfall(data, "change", id="id", by="arm", panels="half")
    names = plot._groups()
    new = plot.groups(colors=["#ff0000", "#0000ff"])
    assert colors(new) == {names[0]: {"#ff0000"}, names[1]: {"#0000ff"}}


def test_a_white_color_in_a_list_has_an_outline():
    plot = white_bars().groups(colors=["white", "black"])
    assert all(e != "none" for f, e, _ in fills(plot, "bars") if f == "#ffffff")


def test_events_are_no_groups_of_the_list():
    plot = EVERY["lanes"]()
    assert plot._groups() == ("Arm A", "Arm B", "Arm C")
    assert picture(plot.groups(colors=THREE)) != picture(plot)


def test_your_own_figure():
    rows = pd.DataFrame({"x": [1, 2] * 2, "y": [1, 2, 3, 4], "arm": [*"AABB"]})
    plot = ts.plot.Figure(rows, x="x", by="arm").add_line(y="y")
    assert colors(plot.groups(colors=["red", "blue"]))["B"] == {"#0000ff"}
