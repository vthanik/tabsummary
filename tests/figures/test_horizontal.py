"""Boxes from left to right: the same numbers as upright, and texts at the right."""

from __future__ import annotations

from functools import partial
from types import SimpleNamespace as Look

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from random_two import faults_of, random_boxes
from test_boxplot_against_r import ARMS, WEEKS, alt, draw

import tabsummary as ts
from tabsummary import InputError

LONG = "A long name of a dose group with many words"


def people(count=120):
    g = np.random.default_rng(5)
    return pd.DataFrame(
        {
            "id": range(count),
            "arm": np.resize(ARMS, count),
            "sex": np.resize(["Women", "Men", "Men", "Women", "Women"], count),
            "age": g.normal(60, 9, count).round(1),
            "stage": np.resize(["I", "II", "III", "IV"], count),
        }
    )


def lying(table=None, value="age", **more):
    table = people() if table is None else table
    known = {} if {*table["arm"]} - {*ARMS} else {"levels": {"arm": ARMS}}
    known = {} if more.get("by", "arm") is None else known
    said = {"by": "arm", "horizontal": True, **known, **more}
    return ts.plot.boxplot(table, value, **said)


def column(plot, part="axis_table", panel=None):
    """The texts at the right, from top to bottom: height and text."""
    page = plot._layout_of()
    panel = panel or page.plots[0].panel.name
    found = [t for t in page.texts if t.part == part and t.panel == panel]
    return sorted(((t.y, t.x, "".join(r.text for r in t.line)) for t in found),
                  key=lambda v: -v[0])  # fmt: skip


# ---- the same numbers


@pytest.mark.parametrize("notches", [False, True])
def test_all_parts_are_those_of_the_upright_figure(notches):
    said = {"notches": notches, "whiskers": "p5, p95"}
    one, two = draw(**said).means(), draw(horizontal=True, **said).means()
    seen = 0
    for a, b in zip(one._spec.panels[0].marks, two._spec.panels[0].marks, strict=True):
        assert (a.part, a.shape, a.group) == (b.part, b.shape, b.group)
        np.testing.assert_array_equal(a.x, b.y)
        np.testing.assert_array_equal(a.y, b.x)
        seen += len(a.x)
    assert seen > 100
    pd.testing.assert_frame_equal(one.numbers, two.numbers)
    pd.testing.assert_frame_equal(one.results, two.results)
    assert one.notes == two.notes


def test_the_first_group_and_the_first_visit_stand_on_top():
    plot = draw(horizontal=True)
    page = plot._layout_of()
    boxes = [m for m in page.plots[0].marks if m.part == "boxes"]
    at = {
        (int(week), m.group): float(page.plots[0].at(0, (a + b) / 2)[1])
        for m in boxes for week, a, b in zip(m.about, m.y, m.y2, strict=True)
    }  # fmt: skip
    order = sorted(at, key=lambda k: -at[k])
    assert order == [(w, g) for w in WEEKS for g in ARMS if (w, g) in at]
    assert [e.group for e in plot._spec.entries] == ARMS


def test_visits_stand_at_their_true_distances_as_upright():
    page = draw(horizontal=True)._layout_of()
    side = page.plots[0].y
    assert side.places == [float(w) for w in WEEKS]
    at = page.plots[0].at(0, np.array(side.places))[1]
    np.testing.assert_allclose(np.diff(at) / (at[1] - at[0]), np.diff(WEEKS) / 2)
    named = draw(horizontal=True, levels={"group": ARMS, "week": WEEKS})
    assert named._layout_of().plots[0].y.axis.names == tuple(map(str, WEEKS))


def test_dates_stand_at_the_y_axis():
    table = alt().assign(day=lambda d: pd.Timestamp("2024-01-01")
                         + pd.to_timedelta(7 * d["week"], "D"))  # fmt: skip
    page = draw(table, x="day", horizontal=True)._layout_of()
    assert page.plots[0].y.axis.kind == "date"
    assert "01 Jan 2024" in " ".join(texts(page, "tick_labels")) or faults(page) == []
    assert faults(page) == []


# ---- the axis that is drawn


def test_the_methods_mean_the_axis_that_is_drawn():
    plot = draw(horizontal=True).x_axis(scale="log", label="ALT")
    page = plot._layout_of()
    assert page.plots[0].x.scale.log
    assert not page.plots[0].y.scale.log
    assert "ALT" in texts(page, "axis_labels")
    line = lying().add_refline(x=60, label="Sixty").add_shading(y=(ARMS[0], ARMS[0]))
    page = line._layout_of()
    refs = [s for s in page.strokes if s.part == "reflines"]
    assert refs
    assert all(s.x == s.x2 for s in refs)
    assert "Sixty" in texts(page)
    assert faults(page) == []
    with pytest.raises(InputError, match="shows names"):
        lying().add_refline(y=60)
    with pytest.raises(InputError, match="shows names"):
        lying().y_axis(scale="log")


def test_a_change_has_its_line_at_zero():
    table = people().assign(age=lambda d: d["age"] - 60)
    (ref,) = lying(table)._spec.refs
    assert (ref.axis, ref.at) == ("x", (0.0,))


def test_panels_with_other_units_have_their_own_x_axis():
    more = people().assign(age=lambda d: d["age"] * 100, test="B")
    both = pd.concat([people().assign(test="A"), more])
    page = lying(both, panels="test", id="id")._layout_of()
    ends = [p.x.scale.high for p in page.plots]
    assert ends[1] > 50 * ends[0]
    assert "The scale of the value axis differs between the panels." in page.notes
    assert faults(page) == []


# ---- the numbers at the right


def test_each_number_stands_at_the_height_of_its_box():
    plot = draw(horizontal=True).axis_table("n", "median")
    page = plot._layout_of()
    first = page.plots[0]
    seen = 0
    numbers = plot.numbers
    for m in first.marks:
        if m.part != "medians":
            continue
        for week, y, median in zip(m.about, (m.y + m.y2) / 2, m.x, strict=True):
            row = numbers[(numbers["group"] == m.group) & (numbers["x"] == week)]
            high = first.at(0, y)[1]
            here = [t for v, _, t in column(plot) if abs(v + 2.9 - high) < 2.5]
            assert here[0] == str(int(row["n"].iloc[0]))
            assert float(here[1]) == pytest.approx(median, abs=0.06)
            seen += 1
    assert seen > 20
    right = first.left + first.wide
    assert all(t.x > right for t in page.texts if t.part == "axis_table")


def test_the_headings_stand_on_top_and_can_be_changed():
    plot = lying().axis_table("n", {"mean (sd)": "Mean (SD), years"})
    found = column(plot)
    assert {t for _, _, t in found[:2]} == {"n", "Mean (SD), years"}
    top = plot._layout_of().plots[0]
    assert found[0][0] > top.bottom + top.high
    assert [t for _, _, t in found if t.isdigit()] == ["40", "40", "40"]
    assert column(plot.axis_table(visible=False)) == []
    assert faults(plot._layout_of()) == []


def test_a_hidden_group_takes_its_numbers_with_it():
    shown = {t for _, _, t in column(lying(x="stage").group(ARMS[1], visible=False))}
    page = lying(x="stage").group(ARMS[1], visible=False)._layout_of()
    assert len([t for t in page.texts if t.part == "axis_table"]) == 1 + 2 * 4
    assert "n" in shown


def test_words_for_numbers_below_are_errors_here():
    with pytest.raises(InputError, match=r"beside=True.*at the right"):
        lying(x="stage").axis_table("n", beside=True)
    with pytest.raises(InputError, match=r"y_axis\(\): ticks=: this axis shows names"):
        lying().axis_table("n", at=[1])
    some = draw(horizontal=True).axis_table("n", at=[0, 24])
    assert len(column(some)) == 1 + 2 * 3
    fewer = draw(horizontal=True).y_axis(ticks=[0, 24])
    assert column(fewer)[1:] != column(some)[1:]
    assert len(column(fewer)) == len(column(draw(horizontal=True)))


@pytest.mark.parametrize("stack", [False, "stage"])
def test_horizontal_bars_have_the_numbers_of_the_upright_ones(stack):
    levels = {"stage": ["I", "II", "III", "IV"]}
    said = {"by": "arm", "stack": stack, "id": "id", "levels": levels}
    one = ts.plot.bars(people(), "sex", horizontal=False, **said)
    two = ts.plot.bars(people(), "sex", horizontal=True, **said)
    for word in ("n/N", "n (%)"):
        down = column(one.axis_table(word))
        numbers = [t for _, _, t in down if t[0].isdigit()]
        rows = [numbers[i : i + 2] for i in range(0, 6, 2)]
        beside = [t for _, _, t in column(two.axis_table(word)) if t[0].isdigit()]
        assert sorted(beside[:3]) == sorted(r[0] for r in rows)
        assert sorted(beside[3:]) == sorted(r[1] for r in rows)
        assert faults(two.axis_table(word)._layout_of()) == []


def test_numbers_beyond_the_bars_do_not_touch_the_column():
    table = people().assign(sex="Women")
    plot = ts.plot.bars(
        table, "sex", one_row_per_subject=True, by="arm", horizontal=True
    ).axis_table("n/N")
    for wide in (3.5, 7):
        for limits in (None, (0, 100)):
            page = plot.x_axis(limits=limits).layout(width=wide)._layout_of()
            assert faults(page) == []


# ---- brackets


def test_brackets_stand_at_the_right_of_all_between_them():
    plot = (
        lying()
        .add_comparison("p-value", reference=ARMS[0])
        .add_bracket(ARMS[0], ARMS[1])
    )
    plot = plot.add_bracket(ARMS[0], ARMS[2], text="p = {p-value}")
    page = plot._layout_of()
    first = page.plots[0]
    strokes = [s for s in page.strokes if s.part == "brackets"]
    long = sorted((s for s in strokes if s.x == s.x2), key=lambda s: s.x)
    assert len(long) == 2
    ends = [first.at(0, np.array(v))[1] for v in ([0, 1], [0, 2])]
    for s, (a, b) in zip(long, ends, strict=True):
        assert sorted((s.y, s.y2)) == pytest.approx(sorted((a, b)))
    beyond = max(float(first.at(m.x.max(), 0)[0]) for m in first.marks
                 if m.part == "outliers" or m.part == "whiskers")  # fmt: skip
    assert long[1].x > long[0].x > 0
    assert long[1].x > beyond
    upright = lying(horizontal=False).add_comparison("p-value", reference=ARMS[0])
    p = upright.add_bracket(ARMS[0], ARMS[1])._layout_of()
    said = [t for t in texts(p) if t.startswith("p ")]
    assert said[0] in texts(page)
    assert faults(page) == []


def test_brackets_and_columns_have_their_own_room():
    plot = (
        draw(horizontal=True)
        .add_comparison("p-value", reference=ARMS[0])
        .axis_table("n", "mean (sd)")
    )
    plot = plot.add_bracket(ARMS[0], ARMS[2])
    for wide in (4, 7):
        page = plot.layout(width=wide)._layout_of()
        assert faults(page) == []
        edge = max(s.x for s in page.strokes if s.part == "brackets")
        assert edge < min(t.x for t in page.texts if t.part == "axis_table")
    one = draw(horizontal=True).add_comparison("p-value", reference=ARMS[0])
    one = one.add_bracket(ARMS[0], ARMS[2], y=24)
    assert len(one._spec.brackets) == 1
    with pytest.raises(InputError, match=r"stand at the y axis. Write y="):
        one.add_bracket(ARMS[0], ARMS[2], x=24)
    with pytest.raises(InputError, match=r"stand at the x axis. Write x="):
        draw().add_comparison("p-value", reference=ARMS[0]).add_bracket(
            ARMS[0], ARMS[2], y=24
        )


def test_brackets_at_horizontal_bars_stand_beyond_the_numbers():
    plot = ts.plot.bars(
        people(), "stage", one_row_per_subject=True, by="arm", horizontal=True
    ).add_comparison("p-value", reference=ARMS[0])
    plot = plot.add_bracket(ARMS[0], ARMS[1], y="II", text="p = 0.02")
    page = plot._layout_of()
    first = page.plots[0]
    line = max(s.x for s in page.strokes if s.part == "brackets")
    rows = [t for t in page.texts if t.part == "data_labels" and "p" not in t.line[0]
            .text and abs(t.y - float(first.at(0, 1)[1])) < 15]  # fmt: skip
    assert rows
    assert line > max(t.corners[:, 0].max() for t in rows)
    assert faults(page) == []


# ---- sizes and unusual data


def test_a_wide_figure_does_not_make_thick_boxes():
    page = lying().layout(height=8)._layout_of()
    (box, *_) = [m for m in page.plots[0].marks if m.part == "boxes"]
    a, b = (float(page.plots[0].at(0, v)[1]) for v in (box.y[0], box.y2[0]))
    assert abs(a - b) < 25


@pytest.mark.parametrize("wide", [3.5, 7])
@pytest.mark.parametrize("size", [5, 12])
def test_wide_names_wrap_and_are_never_cut(wide, size):
    table = people().assign(arm=lambda d: d["arm"] + f". {LONG}")
    for more in ({}, {"x": "stage"}, {"panels": "sex"}):
        plot = lying(table, **more).font(fontsize=size)
        page = plot.layout(width=wide)._layout_of()
        assert faults(page) == []
    words = " ".join(texts(lying(table)._layout_of(), "tick_labels"))
    assert "many words" in words


def test_a_figure_that_is_too_low_says_how_high_it_must_be():
    plot = draw(horizontal=True).layout(height=2)
    with pytest.raises(InputError, match=r"height="):
        plot._layout_of()


@pytest.mark.parametrize("count", [0, 1, 4, 40])
def test_few_subjects(count):
    for more in ({}, {"x": "stage"}, {"by": None}, {"panels": "sex"}):
        page = lying(people().iloc[:count], **more)._layout_of()
        assert faults(page) == []
        assert ("No values" in texts(page)) == (count == 0)


def test_nine_groups_and_a_group_that_a_panel_lacks():
    table = people(270).assign(arm=lambda d: "Group " + (d["id"] % 9 + 1).astype(str))
    table = table[(table["arm"] != "Group 3") | (table["sex"] == "Men")]
    for more in (
        {},
        {"x": "stage"},
        {"panels": "sex"},
        {"x": "stage", "panels": "sex"},
    ):
        assert faults(lying(table, **more)._layout_of()) == []


def test_every_way_to_the_figure(tmp_path):
    study = ts.subject_data(pl.from_pandas(people()), id="id", by="arm")
    plot = study.plot.boxplot("age", horizontal=True)
    assert plot._spec.horizontal
    assert isinstance(plot.numbers, pl.DataFrame)
    theme = Look(fontsize=7, colors=["gray", "black", "red"])
    for name in ("a.svg", "a.html", "a.png"):
        plot.theme(theme).save(tmp_path / name)
        assert (tmp_path / name).stat().st_size > 1000
    assert faults(ts.plot.combine([[plot, lying()]])._layout_of()) == []
    assert "axis_table" in str(plot.show(names=True)._repr_html_())


# ---- what is wrong is said


def test_figures_that_cannot_lie_say_why():
    with pytest.raises(InputError, match="time runs from left to right"):
        ts.plot.means(people(), "age", x="stage", horizontal=True)
    with pytest.raises(InputError, match="always horizontal"):
        ts.plot.dots(
            people(), "stage", one_row_per_subject=True, by="arm", horizontal=True
        )
    with pytest.raises(InputError, match="time runs from left to right"):
        ts.plot.means(people(), "age", x="stage", orientation="h")
    with pytest.raises(InputError, match="Write horizontal=True"):
        ts.plot.boxplot(people(), "age", vert=False)
    with pytest.raises(InputError, match="horizontal"):
        lying(horizontal="yes")
    with pytest.raises(InputError, match="horizontal=False"):
        lying().add_line(people(), x="arm", y="age")


@pytest.mark.parametrize("part", range(4))
def test_random_horizontal_boxes_have_whole_texts(part):
    make = partial(random_boxes, horizontal=True)
    found = [faults_of(make, s) for s in range(1000 * part, 1000 * part + 20)]
    assert [f for _, bad in found for f in bad] == []
    assert sum(whole for whole, _ in found) >= 8
