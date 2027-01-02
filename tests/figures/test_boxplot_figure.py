"""Box plot: its numbers, its places, p-values and brackets."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pandas as pd
import pytest
from looking import and_joined, faults, texts
from random_figures import SIZES, WIDTHS
from random_two import faults_of, random_boxes
from scipy.stats import mannwhitneyu, ttest_ind

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._layout import corners_of

rng = np.random.default_rng(8)
ARMS = ["Placebo", "Low Dose", "High Dose"]
VISITS = ["Baseline", "Week 8", "Week 16"]
LAB = pd.DataFrame(
    [
        {
            "id": f"{arm} {i}", "arm": arm, "sex": ["Women", "Men"][i % 2],
            "visit": visit, "week": 8 * k, "alt": float(v),
            "day": pd.Timestamp(["2024-01-01", "2024-02-26", "2024-04-22"][k]),
        }
        for a, arm in enumerate(ARMS) for i in range(24)
        for k, visit in enumerate(VISITS)
        for v in [round(rng.gamma(4, 5 + a), 1)]
    ]
)  # fmt: skip
FIRST = LAB[LAB["visit"] == "Baseline"]
LEVELS = {"arm": ARMS, "visit": VISITS}


def one(data=FIRST, **more):
    return ts.plot.boxplot(
        data, "alt", **{"by": "arm", "levels": {"arm": ARMS}, **more}
    )


def visits(data=LAB, **more):
    said = {"x": "visit", "by": "arm", "id": "id", "levels": LEVELS}
    return ts.plot.boxplot(data, "alt", **{**said, **more})


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def brackets(plot):
    """The level lines of the brackets of a page: left, right, height."""
    page = plot._layout_of()
    return sorted(
        (
            (s.x, s.x2, s.y)
            for s in page.strokes
            if s.part == "brackets" and s.y == s.y2
        ),
        key=lambda v: v[2],
    )


# ---- numbers


def test_the_marks_stand_at_the_numbers():
    plot = one()
    numbers = plot.numbers.set_index("group")
    for m in marks(plot, "boxes"):
        assert (m.y[0], m.y2[0]) == (numbers["q1"][m.group], numbers["q3"][m.group])
    for m in marks(plot, "medians"):
        assert m.y[0] == numbers["median"][m.group]
    for m in marks(plot, "whiskers"):
        assert {*m.y2} == {numbers["low"][m.group], numbers["high"][m.group]}
    beyond = {m.group: len(m.y) for m in marks(plot, "outliers")}
    assert beyond == {g: n for g, n in numbers["beyond"].items() if n}


# ---- places


def test_a_group_without_values_keeps_its_place():
    gone = LAB[~((LAB["arm"] == "Low Dose") & (LAB["visit"] == "Week 8"))]
    full, less = visits(), visits(gone)
    a = {m.group: m.x for m in marks(full, "boxes")}
    b = {m.group: m.x for m in marks(less, "boxes")}
    np.testing.assert_allclose(b["High Dose"], a["High Dose"])
    np.testing.assert_allclose(b["Low Dose"], np.delete(a["Low Dose"], 1))
    said = " ".join(texts(less._layout_of(), "axis_table"))
    assert "Low Dose" in said
    nobody = one(levels={"arm": ["Placebo", "Never", *ARMS[1:]]})
    at = [float(m.x[0] + m.x2[0]) / 2 for m in marks(nobody, "boxes")]
    assert at == pytest.approx([0, 2, 3])
    assert "Never" in texts(nobody._layout_of(), "tick_labels")
    assert len(marks(nobody, "boxes")) == 3


def test_numbers_and_dates_stand_to_scale_and_names_do_not():
    data = LAB.assign(week=LAB["week"].replace({16: 32}))
    boxes = marks(visits(data, x="week", levels={"arm": ARMS}), "medians")[1]
    middle = (boxes.x + boxes.x2) / 2
    assert np.diff(middle) == pytest.approx([8, 24])
    names = marks(visits(data, x="week", levels={"arm": ARMS, "week": [0, 8, 32]}),
                  "medians")[1]  # fmt: skip
    assert np.diff((names.x + names.x2) / 2) == pytest.approx([1, 1])
    page = visits(x="day", levels={"arm": ARMS})._layout_of()
    assert any("2024" in t or "Jan" in t for t in texts(page, "tick_labels"))
    assert faults(page) == []
    near = LAB.assign(week=LAB["week"].replace({8: 0.1, 16: 500}))
    plot = visits(near, x="week", levels={"arm": ARMS})
    assert "The axis of week is not drawn to scale." in plot.notes


def test_panels_and_groups_and_a_whole():
    plot = one(
        panels="sex",
        total="All",
        levels={"arm": and_joined(ARMS, "Any dose", ARMS[1:])},
    )
    page = plot._layout_of()
    assert [p.panel.name for p in page.plots] == ["Men", "Women"] or [
        p.panel.name for p in page.plots] == ["Women", "Men"]  # fmt: skip
    assert {*plot.numbers["group"]} == {*ARMS, "Any dose", "All"}
    women = FIRST[FIRST["sex"] == "Women"]["alt"]
    at = plot.numbers.set_index(["panel", "group"])
    assert at.loc[("Women", "All"), "n"] == len(women)
    assert at.loc[("Women", "All"), "mean"] == pytest.approx(women.mean())
    alone = ts.plot.boxplot(FIRST, "alt", where={"arm": "Placebo"})
    assert len(alone.numbers) == 1 and faults(alone._layout_of()) == []


# ---- parts


def test_what_is_seen_at_first_and_what_the_methods_show():
    plot = one()
    assert not marks(plot, "means") and not marks(plot, "points")
    assert marks(plot, "outliers") and len(marks(plot, "boxes")) == 3
    seen = plot.means().points()
    assert len(marks(seen, "means")) == 3
    assert sum(len(m.y) for m in marks(seen, "points")) == len(FIRST)
    assert not marks(seen, "outliers"), "each value is drawn once"
    said = " ".join(seen._layout_of().notes)
    assert "Diamonds = means." in said and "Points = individual values." in said
    assert "Circles" not in said and "Diamonds" not in " ".join(plot._layout_of().notes)
    assert not marks(plot.outliers(visible=False), "outliers")


def test_the_values_are_spread_the_same_way_each_time():
    a, b = (marks(one().points(), "points") for _ in range(2))
    for m, n in zip(a, b, strict=True):
        assert np.array_equal(m.x, n.x) and len({*m.x}) == len(m.x)
    boxes = {m.group: m for m in marks(one(), "boxes")}
    for m in a:
        assert boxes[m.group].x[0] <= m.x.min() and m.x.max() <= boxes[m.group].x2[0]


def test_few_values_are_shown_instead_of_a_box():
    few = pd.concat([FIRST[FIRST["arm"] == "Placebo"], FIRST[FIRST["arm"] != "Placebo"]
                     .groupby("arm").head(3)])  # fmt: skip
    plot = one(few)
    shapes = sorted((m.shape, m.group) for m in marks(plot, "boxes"))
    assert shapes == [("bars", "Placebo"), ("points", "High Dose"),
                      ("points", "Low Dose")]  # fmt: skip
    assert any("2 boxes would have fewer than 5 values" in n for n in plot.notes)


def test_the_rows_below():
    said = texts(one()._layout_of(), "axis_table")
    assert said == ["n", "24", "24", "24"]
    more = one().axis_table("n", "median (q1, q3)", "missing")
    page = more._layout_of()
    assert faults(page) == []
    said = " ".join(texts(page, "axis_table"))
    for v in one().numbers["median"]:
        assert f"{np.floor(10 * v + 0.5) / 10:.1f} (" in said
    with pytest.raises(InputError, match="axis_table"):
        one().axis_table("events")
    heads = texts(visits()._layout_of(), "axis_table")
    assert "Number of subjects" in heads
    assert "Number of values" in texts(visits(id=None)._layout_of(), "axis_table")


def test_notches_stay_within_the_box():
    plot = one(notches=True)
    for m in marks(plot, "boxes"):
        at = plot.numbers.set_index("group").loc[m.group]
        assert m.shape == "polygon"
        assert (m.y.min(), m.y.max()) == (at["q1"], at["q3"])
        assert at["median"] in m.y
    assert any("Notch = median" in n for n in plot._layout_of().notes)


def test_panels_with_other_units_have_their_own_scale():
    heavy = FIRST.assign(test="Weight", alt=FIRST["alt"] * 50)
    both = pd.concat([FIRST.assign(test="ALT"), heavy])
    plot = one(both, panels="test", id="id")
    small, large = plot._layout_of().plots
    assert small.y.places[-1] < large.y.places[-1] / 10
    assert "The scale of the value axis differs between the panels." in plot.notes


# ---- comparisons


@pytest.mark.parametrize(
    ("test", "outside"),
    [
        ("wilcoxon", lambda a, b: mannwhitneyu(a, b, method="asymptotic")),
        ("t test", lambda a, b: ttest_ind(a, b, equal_var=False)),
    ],
)
def test_the_p_values_equal_scipy(test, outside):
    found = one().add_comparison("p-value", reference="Placebo", tests=test).results
    found = found[found["statistic"] == "p-value"].set_index("group")
    assert [*found.index] == ARMS[1:] and {*found["versus"]} == {"Placebo"}
    by = {g: v["alt"] for g, v in FIRST.groupby("arm")}
    for g in ARMS[1:]:
        assert found["value"][g] == pytest.approx(
            outside(by[g], by["Placebo"]).pvalue, rel=1e-6
        )
        assert found["method"][g]


def test_who_is_compared():
    def pairs(plot):
        found = plot.results
        found = found[found["statistic"] == "p-value"]
        return [*zip(found["versus"], found["group"], strict=True)]

    assert pairs(one()) == []
    assert len(pairs(one().add_comparison("p-value", reference="all pairs"))) == 3
    assert len(pairs(visits().add_comparison("p-value", reference="Placebo"))) == 6
    across = ts.plot.boxplot(FIRST, "alt", x="arm").add_comparison(
        "p-value", reference="Placebo"
    )
    assert {b for _, b in pairs(across)} == {"Low Dose", "High Dose"}
    pooled = one(levels={"arm": and_joined(ARMS, "Any dose", ARMS[1:])}, id="id")
    pooled = pooled.add_comparison("p-value", reference="all pairs")
    assert len(pairs(pooled)) == 3 and "Any dose" in pooled.numbers["group"].tolist()
    assert "Any dose" not in {g for pair in pairs(pooled) for g in pair}
    with pytest.raises(InputError, match="the same subjects are at Baseline"):
        visits(by=None, levels={"visit": VISITS}).add_comparison(
            "p-value", reference="Baseline"
        )


# ---- brackets


def test_a_bracket_is_above_every_whisker_and_value_between_its_ends():
    for plot in (
        one().add_comparison("p-value", reference="all pairs"),
        one().add_comparison("p-value", reference="all pairs").points(),
    ):
        page = plot.add_bracket("Placebo", "High Dose")._layout_of()
        (line,) = [s for s in page.strokes if s.part == "brackets" and s.y == s.y2]
        (box,) = page.plots
        tops = [top for m in box.marks for _, _, top in corners_of(box, m)]
        assert line.y > max(tops) and faults(page) == []
        said = next(t for t in page.texts if t.part == "data_labels")
        assert said.y > line.y


def test_brackets_lie_above_each_other():
    plot = (
        one()
        .add_comparison("p-value", reference="all pairs")
        .add_bracket("Placebo", "High Dose")
    )
    plot = plot.add_bracket("Placebo", "Low Dose").add_bracket("Low Dose", "High Dose")
    found = brackets(plot)
    wide = max(found, key=lambda v: v[1] - v[0])
    assert len(found) == 3 and wide == found[-1]
    heights = [y for *_, y in found]
    for a, b in pairwise(heights):
        assert b - a > 8
    page = plot._layout_of()
    assert faults(page) == []
    assert (
        page.notes.count("The p-values are not adjusted for multiple comparisons.") == 1
    )
    assert "p-value: Wilcoxon rank sum test." in page.notes


def test_what_a_bracket_says():
    plot = one().add_comparison("p-value", reference="Placebo")
    p = plot.results.set_index(["group", "statistic"])["text"]["High Dose", "p-value"]
    assert f"p = {p}" in texts(plot.add_bracket("High Dose", "Placebo")._layout_of())
    own = one().add_bracket("Placebo", "High Dose", text="n.s.")
    assert "n.s." in texts(own._layout_of()) and own.notes == one().notes
    far = FIRST.assign(alt=FIRST["alt"] + 500 * (FIRST["arm"] == "High Dose"))
    small = (
        one(far)
        .add_comparison("p-value", reference="Placebo")
        .add_bracket("Placebo", "High Dose")
    )
    assert "p < 0.001" in texts(small._layout_of())


def test_a_bracket_at_each_visit_or_at_one():
    plot = visits().add_comparison("p-value", reference="Placebo")
    assert len(brackets(plot.add_bracket("Placebo", "High Dose"))) == 3
    (line,) = brackets(plot.add_bracket("Placebo", "High Dose", x="Week 8"))
    box = plot._layout_of().plots[0]
    middle = box.left + float(box.x.scale(1.0)) * box.wide
    assert line[0] < middle < line[1]
    two = one(panels="sex").add_comparison("p-value", reference="Placebo")
    assert len(brackets(two.add_bracket("Placebo", "High Dose"))) == 2
    assert len(brackets(two.add_bracket("Placebo", "High Dose", panel="Men"))) == 1


def test_without_names_each_comparison_gets_a_bracket():
    plot = one().add_comparison("p-value", reference="Placebo")
    both = plot.add_bracket("Placebo", "Low Dose").add_bracket("Placebo", "High Dose")
    assert plot.add_bracket()._bytes("svg") == both._bytes("svg")
    every = (
        one().add_comparison("p-value", reference="all pairs").add_bracket(color="gray")
    )
    assert len(brackets(every)) == 3 and faults(every._layout_of()) == []
    week = visits().add_comparison("p-value", reference="Placebo")
    assert len(brackets(week.add_bracket())) == 6
    assert len(brackets(week.add_bracket(x="Week 8"))) == 2
    assert len(brackets(week.add_bracket().precision(p=".4f"))) == 6


def test_a_group_that_was_not_compared_at_a_place_gets_no_bracket():
    few = LAB[(LAB["visit"] != "Week 8") | (LAB["arm"] != "High Dose")]
    plot = visits(few).add_comparison("p-value", reference="Placebo")
    assert len(brackets(plot.add_bracket(x="Week 8"))) == 1


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda: one().add_bracket(), r"no groups were compared.*add_comparison"),
        (lambda: one().add_bracket("Placebo"), "name two groups, or none"),
        (lambda: one().add_comparison("p-value",
        reference="Placebo").add_bracket(x="Week 8"),
         "x= is for a figure with by= and x="),
    ],
)  # fmt: skip
def test_what_a_bracket_without_names_needs(call, says):
    with pytest.raises(InputError, match=says):
        call()


def test_a_place_can_be_a_number_of_the_data():
    data = LAB[LAB["week"] != 8]
    for levels in ({"arm": ARMS}, {"arm": ARMS, "week": [0, 16]}):
        plot = visits(data, x="week", levels=levels).add_comparison(
            "p-value", reference="Placebo"
        )
        for x in (16, data["week"].max()):
            (line,) = brackets(plot.add_bracket("Placebo", "High Dose", x=x))
            box = plot._layout_of().plots[0]
            assert box.left + box.wide / 2 < line[0] < line[1] < box.left + box.wide


def test_headings_of_a_line_of_panels_stand_at_one_height():
    data = FIRST.assign(alt=FIRST["alt"] * np.where(FIRST["sex"] == "Men", 1, 0.6))
    plot = (
        one(data, panels="sex")
        .add_comparison("p-value", reference="Placebo")
        .add_bracket("Placebo", "High Dose")
    )
    at = {round(t.y, 3) for t in plot._layout_of().texts if t.part == "panel_labels"}
    assert len(at) == 1


def test_a_bracket_in_a_figure_with_chosen_limits_stays_near_the_axis():
    plot = (
        one()
        .add_comparison("p-value", reference="Placebo")
        .y_axis(limits=(0, 15))
        .layout(height=4)
    )
    page = plot.add_bracket("Placebo", "High Dose")._layout_of()
    (line,) = [s for s in page.strokes if s.part == "brackets" and s.y == s.y2]
    (box,) = page.plots
    assert 0 < line.y - box.bottom - box.high < 12


@pytest.mark.parametrize(
    ("said", "message"),
    [
        (
            ("Placebo", "Low dose"),
            r"add_bracket\(\): there is no 'Low dose'.*'Low Dose'",
        ),
        (("Placebo", "Placebo"), "two different groups"),
        (("Low Dose", "High Dose"), "were not compared"),
    ],
)
def test_errors_of_a_bracket(said, message):
    with pytest.raises(InputError, match=message):
        one().add_comparison("p-value", reference="Placebo").add_bracket(*said)


def test_a_figure_without_groups_side_by_side_has_no_brackets():
    curves = ts.plot.survival(FIRST.assign(e=1), time="alt", event={"e": 1}, by="arm")
    with pytest.raises(InputError):
        curves.add_bracket("Placebo", "High Dose")
    with pytest.raises(InputError, match="x= is for a figure with by= and x="):
        one().add_comparison("p-value", reference="Placebo").add_bracket(
            "Placebo", "High Dose", x=1
        )


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({"x": "visitt"}, "x=.*'visit'"),
        ({"by": "armm"}, "'arm'"),
        ({"whiskers": "iqr"}, "whiskers"),
        ({"x": "alt"}, "too many to show each"),
        ({"panels": ["sex"]}, "panels=: write one variable"),
    ],
)
def test_errors_say_what_to_write(more, message):
    with pytest.raises(InputError, match=message):
        one(LAB, **{"levels": None, **more})


# ---- room


@pytest.mark.parametrize("fontsize", SIZES)
@pytest.mark.parametrize("width", WIDTHS)
def test_the_usual_figure_fits_every_size(width, fontsize):
    plot = visits().add_comparison("p-value", reference="Placebo").means().points()
    plot = plot.add_bracket("Placebo", "High Dose", x="Week 16")
    page = plot.font(fontsize=fontsize).layout(width=width)._layout_of()
    assert faults(page) == []
    assert any(t.startswith("p ") for t in texts(page, "data_labels"))


@pytest.mark.parametrize("part", range(4))
def test_random_box_plots_have_whole_texts(part):
    found = [faults_of(random_boxes, s) for s in range(1000 * part, 1000 * part + 20)]
    assert [f for _, bad in found for f in bad] == []
    assert sum(whole for whole, _ in found) >= 8


def test_the_name_of_the_numbers_below_stands_left_of_the_axis():
    page = one()._layout_of()
    name = next(t for t in page.texts if t.part == "axis_table")
    assert name.corners[:, 0].max() <= page.plots[0].left


def test_texts_of_brackets_moved_from_the_edge_do_not_meet():
    """Found by random figures: both were pushed in from the right edge."""
    plot = (
        one()
        .add_comparison("p-value", reference="all pairs")
        .layout(width=3.5)
        .font(fontsize=12)
    )
    plot = plot.add_bracket("Placebo", "Low Dose", text="A text of several words")
    plot = plot.add_bracket("Low Dose", "High Dose", text="Another one of several")
    assert faults(plot._layout_of()) == []
    assert faults_of(random_boxes, 400051)[1] == []
