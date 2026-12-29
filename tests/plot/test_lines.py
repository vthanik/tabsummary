"""One line for each subject: the corners of the lines against the data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, alt, data, from_r
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

LEVELS = {"group": ARMS}


def draw(table=None, **more):
    more = {"time": "week", "by": "group", "id": "id", "levels": LEVELS, **more}
    return ts.plot.lines(alt() if table is None else table, "value", **more)


def few(count=9):
    return alt()[lambda d: d["id"].isin(d["id"].unique()[:count])]


def drawn_lines(plot, number=0):
    """By subject: the corners of its line. The names are the texts of the mouse."""
    tips = plot._draft.tips
    out = {}
    for line in plot.pages[0].axes[number].lines:
        if (tip := tips.get(line.get_gid())) is not None:
            x, y = line.get_data()
            out[tip.split(",")[0]] = (list(x), list(y))
    return out


def test_each_line_goes_through_the_values_of_its_subject():
    here = drawn_lines(draw())
    want = alt().dropna(subset="value").sort_values(["id", "week"])
    groups = {k: v for k, v in want.groupby("id")}
    assert set(here) == set(groups)
    for subject, (x, y) in here.items():
        assert x == groups[subject]["week"].tolist()
        assert y == groups[subject]["value"].tolist()


def test_thick_line_is_the_mean_of_r():
    plot = draw(stats="mean")
    here = drawn_lines(plot)
    for group in ARMS:
        x, y = here[group]
        assert len(x) == 10
        assert y == pytest.approx([from_r("visits", group, int(w), "mean") for w in x])
    assert "Thick line: mean at each visit." in plot.notes


def test_small_figures_hold_their_own_subjects_on_one_scale():
    plot = draw(panels="group")
    who = data("people").set_index("id")["group"]
    for i, group in enumerate(ARMS):
        assert {who[s] for s in drawn_lines(plot, i)} == {group}
    assert len({ax.get_ylim() for ax in plot.pages[0].axes}) == 1


def test_tests_with_other_units_have_their_own_scale():
    plot = draw(data("labs"), panels="test")
    assert len({ax.get_ylim() for ax in plot.pages[0].axes}) == 2


def test_strong_lines_are_named_and_the_others_grey():
    one = alt()["id"].iloc[0]
    plot = draw(highlight=[one])
    assert one in words(plot.pages[0])
    colors = [
        (line.get_color(), plot._draft.tips[line.get_gid()].split(",")[0])
        for line in plot.pages[0].axes[0].lines
        if line.get_gid() in plot._draft.tips
    ]
    assert {name for color, name in colors if color != "#C3C8CF"} == {one}
    assert "Others" in words(plot.pages[0])


def test_few_lines_have_a_symbol_at_each_value():
    marks = {
        str(x.get_marker()) for x in draw(few()).pages[0].axes[0].lines if x.get_gid()
    }
    assert marks == {"o", "s", "^"}


def test_one_value_is_a_point_and_is_counted():
    counts = alt().dropna(subset="value").groupby("id").size()
    single = int((counts == 1).sum())
    plot = draw()
    assert f"{single} lines have only one value and are points." in plot.notes
    alone = [
        x for x in plot.pages[0].axes[0].lines
        if len(x.get_xdata()) == 1 and x.get_marker() not in ("None", None)
    ]  # fmt: skip
    assert len(alone) == single


def test_a_thin_line_stops_before_the_visit_that_stands_apart():
    table = pd.DataFrame(
        {"id": ["a"] * 4 + ["b"], "visit": ["1", "2", "3", "Highest", "Highest"]}
    ).assign(value=[1.0, 2, 3, 9, 7])
    plot = ts.plot.lines(table, "value", time="visit", id="id", apart="Highest")
    lines = [x for x in plot.pages[0].axes[0].lines if x.get_gid() in plot._draft.tips]
    assert sorted(list(x.get_ydata()) for x in lines) == [[1, 2, 3], [7], [9]]
    assert "1 line has only one value and is a point." in plot.notes
    # The name of a strong line stands once, at its last value.
    strong = ts.plot.lines(
        table, "value", time="visit", id="id", apart="Highest", highlight="a"
    )
    assert words(strong.pages[0]).count("a") == 1


def test_two_visits_that_stand_apart_are_not_joined():
    table = pd.DataFrame({"id": ["a"] * 4, "visit": ["1", "2", "Low", "High"]})
    table["value"] = [1.0, 2, 1, 9]
    for more, part in (({}, "lines"), ({"stats": "mean"}, "mean")):
        plot = ts.plot.lines(
            table, "value", time="visit", id="id", apart=["Low", "High"], **more
        )
        lines = [x for x in plot.pages[0].axes[0].lines if x.get_gid()]
        found = [list(x.get_ydata()) for x in lines]
        assert max(map(len, found)) == 2 and [9] in found and [1] in found, part


def test_the_legend_of_many_lines_looks_like_the_lines():
    def keys(plot):
        words(plot.pages[0])
        (section,) = plot.pages[0].sections
        return [(e.look["linestyle"], e.look["marker"]) for e in section.entries]

    dashes, signs = zip(*keys(draw()), strict=True)
    assert len({*map(str, dashes)}) == 3  # the groups differ in grey print too
    assert signs == ("None",) * 3
    assert len({*keys(draw(few()))}) == 3
    assert len({dash for dash, _ in keys(draw(line_types={"Placebo": "dotted"}))}) > 1
    assert {sign for _, sign in keys(draw(symbols="square"))} == {"s"}
    assert len({*keys(draw(stats="mean"))}) == 3  # the thick lines have them


def test_values_beyond_the_axis_and_below_zero_are_counted():
    plot = draw(y_axis={"max": 80})
    beyond = int((alt()["value"] > 80).sum())
    assert f"{beyond} values lie beyond the axis and cannot be seen." in plot.notes
    zero = alt().copy()
    zero.loc[zero.index[:3], "value"] = 0
    notes = draw(zero, y_axis="log").notes
    assert "3 values are 0 or below and cannot be shown on a log axis." in notes


def test_numbers_below():
    said = words(draw(few(), numbers_below="n").pages[0])
    assert "Number of subjects" in said
    assert "Number of subjects" not in words(draw(few()).pages[0])


def test_exact_days_stand_true_to_scale():
    here = drawn_lines(draw(time="day"))
    subject = alt()["id"].iloc[0]
    want = alt()[lambda d: d["id"] == subject].dropna(subset="value")
    assert here[subject][0] == sorted(want["day"])


def test_polars_and_subject_data():
    people = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels=LEVELS
    )
    table = pl.from_pandas(alt().drop(columns="group"))
    plot = people.plot.lines(table, "value", time="week")
    assert drawn_lines(plot) == drawn_lines(draw())


@pytest.mark.parametrize("table", ["empty", "missing", "one"])
def test_hardly_any_data(table):
    rows = {
        "empty": alt().iloc[:0], "missing": alt().assign(value=np.nan),
        "one": alt().iloc[:1],
    }[table]  # fmt: skip
    plot = draw(rows)
    check_readable(plot)
    assert ("No values" in words(plot.pages[0])) == (table != "one")


def test_readable_with_many_small_figures():
    table = few().assign(id=lambda d: "Subject with a very long number " + d["id"])
    check_readable(draw(table, panels="id", time="visit"))
    check_readable(draw(table, highlight=list(table["id"].unique()[:5])))


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"time": None}, "time="),
        ({"stats": "mean (sd)"}, "only a line"),
        ({"stats": "mean", "time": "day"}, "too many"),
        ({"highlight": ["nobody"]}, "not in this figure"),
        ({"total": True}, "no meaning"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_two_values_of_one_subject_are_an_error():
    with pytest.raises(InputError, match="has 2 values"):
        draw(pd.concat([alt(), alt().iloc[:1]]))


def test_strong_lines_without_groups_have_their_own_colors():
    two = list(alt()["id"].unique()[:2])
    plot = draw(by=None, levels=None, highlight=two)
    colors = {
        plot._draft.tips[line.get_gid()]: line.get_color()
        for line in plot.pages[0].axes[0].lines
        if line.get_gid() in plot._draft.tips
    }
    assert len({colors[s] for s in two}) == 2


def test_small_figures_with_few_and_many_lines_look_the_same():
    table = few(20)
    small = table["id"].unique()[:3]
    table = table.assign(half=table["id"].isin(small).map({True: "few", False: "many"}))
    for more in ({}, {"stats": "mean"}):
        axes = draw(table, by=None, levels=None, panels="half", **more).pages[0].axes
        thin = [{line.get_linewidth() for line in ax.lines[:3]} for ax in axes[:2]]
        assert thin[0] == thin[1] == {0.7}


def test_the_mean_stands_out_among_few_lines():
    lines = draw(few(), stats="mean").pages[0].axes[0].lines
    assert min(line.get_linewidth() for line in lines) == 0.7
    assert all(li.get_marker() == "None" for li in lines if li.get_linewidth() == 0.7)
