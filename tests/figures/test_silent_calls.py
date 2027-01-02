"""No call is ignored without a word, and no text or line stands at a wrong place.

What no test here sees: a new method that nobody thought of here.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from looking import texts
from test_every_figure import EVENTS, FIGURES, OTHERS, PEOPLE, TIME, VISITS

import tabsummary as ts
from tabsummary import InputError

EVERY = {**FIGURES, **OTHERS}


def ticks(plot: Any, which: str) -> list[str]:
    return [str(t) for t in getattr(plot._layout_of().plots[0], which).texts]


def test_nine_groups_can_be_drawn() -> None:
    rows = [(x, f"G{g}", g + x) for g in range(9) for x in range(3)]
    many = pd.DataFrame(rows, columns=["x", "g", "y"])
    assert ts.plot.Figure(many, x="x", by="g").add_line(y="y")._bytes("png", 60)
    both = EVERY["cumulative_incidence"](competing_curves=True)
    assert both._bytes("png", 60)


# ---- an axis whose neighbor measures the same


@pytest.mark.parametrize(
    "said",
    [{"ticks": {"1.0": 0, "0.0": 100}}, {"reverse": True}],
)
def test_words_and_direction_of_one_axis_stay_there(said) -> None:
    plot = EVERY["roc"]()
    turned = plot.x_axis(**said)
    assert ticks(turned, "x") != ticks(plot, "x") or "reverse" in said
    assert ticks(turned, "y") == ticks(plot, "y")
    assert turned._layout_of().plots[0].y.scale(0.0) == 0


def test_the_range_of_one_axis_holds_for_both() -> None:
    plot = EVERY["roc"]().x_axis(limits=(0, 50))
    assert ticks(plot, "x") == ticks(plot, "y")


# ---- your own numbers below the axis

P = pd.DataFrame({"week": [0, 4, 8], "p": ["0.81", "0.32", "0.04"]})


def test_numbers_without_groups_have_one_row() -> None:
    plot = EVERY["means"]().add_table(P, x="week", text="p", label="p-value")
    below = texts(plot._layout_of(), "axis_table")
    assert below[-4:] == ["p-value", "0.81", "0.32", "0.04"]
    assert below.count("p-value") == 1


def test_numbers_without_groups_have_no_place_below_single_boxes() -> None:
    plot = ts.plot.boxplot(VISITS, "y", x="week", by="arm", id="id")
    plot = plot.add_table(P, x="week", text="p", label="p-value")
    assert "0.04" in texts(plot._layout_of(), "axis_table")
    with pytest.raises(InputError, match="beside=True"):
        plot.axis_table(beside=True)._layout_of()


def test_a_table_takes_the_names_of_visits() -> None:
    named = VISITS.assign(visit="Week " + VISITS["week"].astype(str))
    plot = ts.plot.means(named, "y", x="visit", by="arm", id="id")
    table = P.assign(visit="Week " + P["week"].astype(str))
    plot = plot.add_table(table, x="visit", text="p")
    assert "0.04" in texts(plot._layout_of(), "axis_table")


# ---- places


@pytest.mark.parametrize("words", [{"y": 5}, {"x": 5}])
def test_a_number_is_no_place_among_names(words) -> None:
    plot = EVERY["bars"](horizontal="y" in words)
    with pytest.raises(InputError, match=r"shows names.*Write "):
        plot.add_refline(**words)


def test_a_text_beyond_the_axis_is_counted() -> None:
    plot = EVERY["scatter"]().x_axis(limits=(10, 40)).add_text("far", x=900, y=20)
    assert "Outside the range of the axes: 1 text." in plot.notes


def test_a_group_keeps_its_color_in_a_line_that_is_put_in() -> None:
    plot = EVERY["means"](data=VISITS, where={"arm": ["Arm A", "Arm C"]})
    own = pd.DataFrame({"arm": ["Arm A", "Arm C"] * 2, "week": [0, 0, 8, 8], "y": 30})
    spec = plot.add_line(own, x="week", y="y", by="arm")._spec
    seen = {(m.group, m.own["color"]) for m in spec.panels[0].marks if m.group}
    assert len(seen) == 2


# ---- other words


def test_new_words_for_a_group_leave_the_numbers_alone() -> None:
    data = PEOPLE.assign(ecog=[str(i % 3) for i in range(len(PEOPLE))])
    plot = ts.plot.survival(data, **TIME, by="ecog", id="id")
    new = plot.replace_text({"0": "Fully active"})
    assert ticks(new, "x")[0] == ticks(new, "y")[0] == "0"


# ---- calls that did nothing


@pytest.mark.parametrize(
    ("make", "says"),
    [
        (lambda: EVERY["bars"]().legend("lines"), "no lines"),
        (lambda: EVERY["states"]().legend("lines"), "no lines"),
        (lambda: EVERY["lines"]().data_labels(), "highlight="),
        (lambda: EVERY["spider"]().data_labels(), "highlight="),
        (lambda: EVERY["roc"](youden=1.5), "youden= is True or False, not 1.5"),
        (lambda: EVERY["butterfly"]().x_axis(limits=(-9, 9)), r"\(0, 9\)"),
        (lambda: EVERY["waterfall"]().tick_labels(axis="x"), "the x axis"),
        (
            lambda: ts.plot.timeline(
                PEOPLE, 0, id="id", bars={"data": EVENTS.assign(a=1, b=9),
                                          "start": "a", "end": "b", "text": "term"},
                levels={"term": ["Rash", "Pain", "Cough"]},
            ),
            "term",
        ),
    ],
)  # fmt: skip
def test_what_does_nothing_is_an_error(make, says) -> None:
    with pytest.raises(InputError, match=says):
        make()._layout_of()


# ---- what the errors say


@pytest.mark.parametrize("name", ["heatmap", "venn", "states"])
def test_no_error_names_a_method_that_the_figure_does_not_have(name) -> None:
    with pytest.raises(InputError, match="stats= is not known") as error:
        EVERY[name](stats="n") if name in FIGURES else getattr(ts.plot, name)(
            EVENTS, "term", id="id", stats="n"
        )
    assert ".stats(" not in str(error.value)


def test_the_size_of_symbols_is_not_the_size_of_the_figure() -> None:
    with pytest.raises(InputError, match=r"\.points\(markersize=8\)"):
        EVERY["scatter"](size="days")


@pytest.mark.parametrize(
    "make",
    [
        lambda: EVERY["scatter"]().layout(dpi=300),
        lambda: EVERY["scatter"]().save("a.png", width=3),
        lambda: ts.plot.combine([EVERY["scatter"]()], sizes=[2, 1]),
        lambda: ts.plot.Figure(PEOPLE, hue="arm"),
    ],
)
def test_an_unknown_word_is_our_error_everywhere(make) -> None:
    with pytest.raises(InputError, match="is not known"):
        make()


def test_small_words() -> None:
    with pytest.raises(InputError, match="an upset plot"):
        EVERY["upset"]().add_stats()
    plot = ts.plot.boxplot(PEOPLE, "y", by="arm", id="id").add_comparison(
        "p-value", reference="Arm A"
    )
    with pytest.raises(InputError, match=r"\{stars\} is not known.*\{p-value\}"):
        plot.add_bracket("Arm A", "Arm B", text="{stars}")


def test_letters_that_the_font_does_not_have_name_the_method() -> None:
    plot = EVERY["scatter"]().y_axis(label="\N{EGYPTIAN HIEROGLYPH A001}")
    with pytest.warns(ts.SummaryWarning, match=r"\.font\("):
        plot._bytes("png", 60)


@pytest.mark.parametrize("name", ["ecdf", "hys_law", "roc", "scatter", "shift"])
def test_a_group_that_is_not_in_a_panel_has_no_row_of_zeros_there(name: str) -> None:
    """``by=`` and ``panels=`` with the same column: each plot has one group."""
    if name == "shift":
        plot = ts.plot.shift(PEOPLE, "y", baseline="x", id="id", by="arm", uln=35,
                             panels="arm")  # fmt: skip
    else:
        plot = FIGURES[name](panels="arm")
    found = plot._spec.results.texts
    assert found
    assert all(panel == group for panel, group in found)


def test_volcano_with_a_panel_that_has_one_group_only() -> None:
    """There is nothing to compare, so it stops and says what to leave out."""
    with pytest.raises(InputError, match="nothing stands side by side"):
        FIGURES["volcano"](panels="arm")


def test_roc_explains_ne_only_where_it_is_printed() -> None:
    plot = FIGURES["roc"](panels="arm")
    assert "NE" not in " ".join(plot.notes)


def test_dates_as_text_are_told_what_to_write_and_it_works() -> None:
    data = pd.DataFrame({
        "id": [1, 2, 1, 2], "v": [1.0, 2, 3, 4],
        "day": ["2024-01-01", "2024-01-01", "2024-02-01", "2024-02-01"],
    })  # fmt: skip
    with pytest.raises(InputError, match=r'write the order.*levels=\{"day"'):
        ts.plot.means(data, "v", x="day", id="id")
    order = {"day": ["2024-01-01", "2024-02-01"]}
    assert ts.plot.means(data, "v", x="day", id="id", levels=order).numbers is not None


def test_no_text_tells_the_old_way_of_writing() -> None:
    """``x_axis={"scale": ...}`` and the like are methods now."""
    old = re.compile(
        r"""(x_axis|y_axis|legend|font)=\{|\bx_lines=|\by_lines=|numbers_below="""
        r"""|["'](scale|ticks|minor_ticks)["']: """
    )
    folder = Path(ts.plot.__file__).parent
    said = [
        f"{file.name}:{node.lineno} {node.value}"
        for file in folder.glob("*.py")
        for node in ast.walk(ast.parse(file.read_text("utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and old.search(node.value)
    ]  # fmt: skip
    assert said == []
