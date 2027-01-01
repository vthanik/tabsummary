"""A line for each subject: the corners against the data, the thick line against R."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults
from test_means_figure import ARMS, GAP, SAID, alt, data, marks, notes, r_numbers, shown

import tabsummary as ts
from tabsummary import InputError


def draw(table=None, value="value", **more):
    return ts.plot.lines(alt() if table is None else table, value, **{**SAID, **more})


def few(count=9):
    return alt()[lambda d: d["id"].isin(d["id"].unique()[:count])]


def threads(plot, panel=0):
    """By subject: the corners of its line, as they are drawn."""
    return {
        m.tip.split(",")[0]: (m.x.tolist(), m.y.tolist())
        for m in marks(plot, "lines", panel) if m.shape == "line"
    }  # fmt: skip


def colors(plot, panel=0):
    looks = plot._looks()
    return {
        m.tip.split(",")[0]: looks.look(m.part, m.group, own=m.own)["color"]
        for m in marks(plot, "lines", panel) if m.shape == "line"
    }  # fmt: skip


# ---- the numbers


def test_each_line_goes_through_the_values_of_its_subject():
    want = alt().dropna(subset="value").sort_values(["id", "week"])
    groups = {k: v for k, v in want.groupby("id") if len(v) > 1}
    here = threads(draw())
    assert len(groups) > 100 and set(here) == set(groups)
    for subject, (x, y) in here.items():
        assert x == groups[subject]["week"].tolist()
        assert y == groups[subject]["value"].tolist()


def test_the_numbers_are_the_data_and_the_mean():
    plot = draw(stats="mean")
    assert [*plot.numbers] == [
        "panel", "group", "subject", "x", "statistic", "value"
    ]  # fmt: skip
    own = plot.numbers.query("statistic == 'value'")
    want = alt().dropna(subset="value").sort_values(["id", "week"])
    got = own.sort_values(["subject", "x"])
    assert got["value"].tolist() == want["value"].tolist()
    assert got["subject"].tolist() == want["id"].tolist()
    assert len(plot.numbers.query("statistic == 'mean'")) == 30


@pytest.mark.parametrize("stats", ["mean", "median"])
def test_the_thick_line_is_that_of_r(stats):
    plot = draw(stats=stats)
    thick = [m for m in marks(plot, f"{stats}s") if m.shape == "line"]
    assert [m.group for m in thick] == ARMS
    for m in thick:
        assert len(m.x) == 10
        assert m.y == pytest.approx(
            [r_numbers()["visits", m.group, str(int(w)), stats] for w in m.x]
        )
    assert f"Thick line = {stats}." in plot.notes


def test_the_geometric_mean():
    plot = draw(stats="geometric mean")
    one = next(m for m in marks(plot, "means") if m.group == "Placebo")
    rows = alt().query("group == 'Placebo' and week == 0")["value"].dropna()
    assert one.y[0] == pytest.approx(np.exp(np.log(rows).mean()))


def test_polars_and_subject_data():
    people = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels={"group": ARMS}
    )
    table = pl.from_pandas(alt().drop(columns="group"))
    plot = people.plot.lines(table, "value", x="week")
    assert threads(plot) == threads(draw())
    assert isinstance(plot.numbers, pl.DataFrame)


def test_actual_days_stand_to_scale():
    subject = alt()["id"].iloc[0]
    want = alt()[lambda d: d["id"] == subject].dropna(subset="value")
    plot = draw(x="day")
    assert threads(plot)[subject][0] == sorted(want["day"])
    with pytest.raises(InputError, match=r"axis_table\(\)"):
        plot.axis_table("n")


# ---- panels


def test_panels_of_groups_have_one_scale_and_panels_of_tests_their_own():
    plot = draw(panels="group")
    who = data("people").set_index("id")["group"]
    for i, group in enumerate(ARMS):
        assert {who[s] for s in threads(plot, i)} == {group}
    scales = [(p.y.scale.low, p.y.scale.high) for p in plot._layout_of().plots]
    assert len(set(scales)) == 1
    tests = draw(data("labs"), panels="test")
    scales = [(p.y.scale.low, p.y.scale.high) for p in tests._layout_of().plots]
    assert len(set(scales)) == 2


def test_panels_with_few_and_many_lines_look_the_same():
    small = few(20)["id"].unique()[:3]
    table = few(20).assign(
        half=lambda d: d["id"].isin(small).map({True: "few", False: "many"})
    )
    for more in ({}, {"stats": "mean"}):
        plot = draw(table, by=None, levels=None, panels="half", **more)
        for i in (0, 1):
            wide = {m.own["linewidth"] for m in marks(plot, "lines", i)}
            assert wide == {0.7}


# ---- highlighted subjects


def test_highlighted_subjects_have_their_name_and_color_the_others_are_gray():
    two = list(alt()["id"].unique()[:2])
    plot = draw(by=None, levels=None, highlight=two)
    here = colors(plot)
    assert len({here[s] for s in two}) == 2
    assert {c for s, c in here.items() if s not in two} == {"#C3C8CF"}
    said = shown(plot)
    assert all(said.count(s) == 1 for s in two) and "Others" in said
    # They lie on top of the others.
    assert {m.tip for m in marks(plot, "lines")[-2:]} == set(two)


def test_a_highlighted_subject_keeps_the_color_of_its_group():
    one = alt()["id"].iloc[0]
    group = alt()["group"].iloc[0]
    plot = draw(highlight=one)
    assert colors(plot)[one] == colors(draw())[one]
    said = shown(plot)
    assert one in said and group in said and "Others" in said
    # The other groups have no line in their color.
    assert {*ARMS} & {*said} == {group}
    assert {*ARMS} <= {*shown(draw(highlight=one, stats="mean"))}


def test_all_highlighted_leaves_no_others():
    table = few(3)
    plot = draw(table, by=None, levels=None, highlight=[*table["id"].unique()])
    assert "Others" not in shown(plot)


# ---- symbols, gaps, visits apart


def test_few_lines_have_a_symbol_at_each_value():
    assert {m.own["marker"] for m in marks(draw(few()), "points")} == {"o", "s", "^"}
    assert not marks(draw(), "points")
    assert marks(draw().points(), "points")


def test_one_value_is_a_symbol_and_is_counted():
    counts = alt().dropna(subset="value").groupby("id").size()
    single = int((counts == 1).sum())
    plot = draw()
    assert f"{single} lines have only one value, shown as a symbol." in plot.notes
    assert sum(m.shape == "points" for m in marks(plot, "lines")) == single


def test_a_missed_visit_breaks_the_line_of_its_subject():
    plot = ts.plot.lines(GAP, "value", x="visit", id="id", by="arm")
    broken = {m.tip for m in marks(plot, "lines") if np.isnan(m.y).any()}
    assert broken and all(tip.endswith(", A") for tip in broken)
    assert "The line is interrupted where a value is missing:" in notes(plot)
    assert " at Week 8" in notes(plot)
    joined = plot.lines(missing="join")
    assert not any(np.isnan(m.y).any() for m in marks(joined, "lines"))
    assert "interrupted" not in notes(joined)


def test_a_line_stops_before_the_visits_that_stand_apart():
    table = pd.DataFrame(
        {"id": ["a"] * 4 + ["b"], "visit": ["1", "2", "3", "Highest", "Highest"]}
    ).assign(value=[1.0, 2, 3, 9, 7])
    more = {"x": "visit", "id": "id", "apart": "Highest"}
    plot = ts.plot.lines(table, "value", **more)
    drawn = sorted((m.shape, m.y.tolist()) for m in marks(plot, "lines"))
    assert drawn == [("line", [1, 2, 3]), ("points", [7]), ("points", [9])]
    assert "1 line has only one value, shown as a symbol." in plot.notes
    strong = ts.plot.lines(table, "value", **more, highlight="a")
    assert shown(strong).count("a") == 1


@pytest.mark.parametrize("more", [{}, {"stats": "mean"}])
def test_two_visits_that_stand_apart_are_not_joined(more):
    table = pd.DataFrame({"id": ["a"] * 4, "visit": ["1", "2", "Low", "High"]})
    table["value"] = [1.0, 2, 1, 9]
    plot = ts.plot.lines(
        table, "value", x="visit", id="id", apart=["Low", "High"], **more
    )
    for part in ("lines", "means")[: 1 + bool(more)]:
        lines = [m.y.tolist() for m in marks(plot, part) if m.shape == "line"]
        assert lines == [[1, 2]]


@pytest.mark.parametrize(
    ("x", "apart"), [("visit", "Last"), ("week", {"Last": 4}), ("visit", ["Last"])]
)
def test_a_visit_apart_keeps_its_values_and_leaves_no_hole(x, apart):
    rows = [
        (i, visit, week, 10 * k + i)
        for k, (visit, week, size) in enumerate(
            [("Baseline", 0, 6), ("Last", 4, 6), ("Week 8", 8, 5), ("Week 24", 24, 4)]
        )
        for i in range(size)
    ]
    table = pd.DataFrame(rows, columns=["id", "visit", "week", "y"])
    plot = ts.plot.lines(table, "y", x=x, id="id", apart=apart)
    lasts = plot.numbers[plot.numbers["x"].map(str).isin(["Last", "4"])]
    assert lasts["value"].tolist() == [10, 11, 12, 13, 14, 15]
    at = sorted({v for m in marks(plot, "points") for v in m.x})
    assert at[:3] == [0, 8, 24] and at[3] > 24


# ---- how it looks


def test_names_of_lines_that_end_together_stay_readable():
    ends = (5.0, 5.02, 5.04, 5.06, 4.9, 4.88, 4.0, 2.0)
    rows = [(k, t, v) for k, end in zip("ABCDEFGH", ends, strict=True)
            for t, v in ((1, 1.0), (2, end))]  # fmt: skip
    table = pd.DataFrame(rows, columns=["id", "t", "v"])
    plot = ts.plot.lines(table, "v", x="t", id="id", highlight=[*"ABCDEFGH"])
    assert not faults(plot._layout_of())
    assert [*"ABCDEFGH"] == sorted(set(shown(plot)) & {*"ABCDEFGH"})
    assert len({*colors(plot).values()}) == 8


def test_the_thick_line_stands_out_and_can_be_changed():
    plot = draw(few(), stats="mean")
    looks = plot._looks()
    thin = {looks.look("lines", m.group, own=m.own)["linewidth"]
            for m in marks(plot, "lines")}  # fmt: skip
    assert thin == {0.7} and not marks(plot, "points")
    plot = plot.means(linewidth=4, linestyle="dashed", marker="square")
    looks = plot._looks()
    look = looks.look("means", "Placebo", own=marks(plot, "means")[0].own)
    assert (look["linewidth"], look["linestyle"]) == (4, "dashed")
    assert not [m for m in marks(plot.means(visible=False), "means")]
    assert "Thick line" not in notes(plot.means(visible=False))


def test_the_key_of_a_mean_is_as_long_as_that_of_a_median():
    def keys(stats):
        page = draw(stats=stats).legend("bottom")._layout_of()
        return {k.size for k in page.keys}

    assert keys("mean") == keys("median")


def test_values_beyond_the_axis_and_below_zero_are_told():
    said = notes(draw().y_axis(limits=(0, 80)))
    assert "Outside the range of the axes: a part of the lines." in said
    zero = alt().reset_index(drop=True)
    zero.loc[:2, "value"] = 0
    with pytest.raises(InputError, match="log axis"):
        draw(zero).y_axis(scale="log")


def test_numbers_below():
    assert "Number of subjects" not in shown(draw(few()))
    said = shown(draw(few()).axis_table("n", "median"))
    assert "Number of subjects" in said and "Median" in said


@pytest.mark.parametrize("kind", ["empty", "missing", "one"])
def test_hardly_any_data(kind):
    rows = {
        "empty": alt().iloc[:0], "missing": alt().assign(value=np.nan),
        "one": alt().dropna(subset="value").iloc[:1],
    }[kind]  # fmt: skip
    plot = draw(rows)
    assert not faults(plot._layout_of())
    assert ("No values" in shown(plot)) == (kind != "one")


@pytest.mark.parametrize("width", [3.5, 4.7, 7.2])
@pytest.mark.parametrize("fontsize", [5, 8, 12])
def test_no_text_is_cut(width, fontsize):
    table = few().assign(id=lambda d: "Subject with a long number " + d["id"])
    five = [*table["id"].unique()[:5]]
    for more in (
        {"highlight": five[:2]}, {"by": None, "levels": None, "highlight": five},
        {"stats": "mean"}, {"panels": "group", "by": None},
    ):  # fmt: skip
        plot = draw(table, **more).font(fontsize=fontsize)
        page = plot.layout(width=width, height="auto")._layout_of()
        assert not faults(page), more


# ---- wrong words


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"x": None}, "x="),
        ({"id": None}, "id="),
        ({"stats": "mean (sd)"}, "only a line"),
        ({"stats": "mean", "x": "day"}, "too many"),
        ({"highlight": ["nobody"]}, "not in this figure"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_a_visit_apart_needs_a_name_of_its_own():
    two = {"Week 4": "Week 8"}
    with pytest.raises(InputError, match="there is already a visit 'Week 4'"):
        ts.plot.lines(GAP, "value", x="visit", id="id", apart=two)
    dated = GAP.assign(on=pd.Timestamp("2024-01-01") + pd.to_timedelta(GAP.day, "D"))
    with pytest.raises(InputError, match="give this visit a name"):
        ts.plot.lines(dated, "value", x="on", id="id", apart="2024-02-26")


def test_two_values_of_one_subject_are_an_error():
    with pytest.raises(InputError, match="2 values"):
        draw(pd.concat([alt(), alt().iloc[:1]]))


def test_a_width_for_the_symbols_of_a_box_plot_is_an_error():
    box = ts.plot.boxplot(alt(), "value", by="group").means()
    with pytest.raises(InputError, match=r"linewidth= is for lines"):
        box.means(linewidth=2)


def test_the_names_of_highlighted_subjects_are_never_left_out():
    seen = 0
    for one in alt()["id"].unique()[:20]:
        if alt()[lambda d, i=one: d["id"] == i]["value"].notna().any():
            plot = draw(highlight=one)
            assert one in shown(plot) and "left out" not in notes(plot)
            seen += 1
    assert seen > 15


def test_a_joined_group_does_not_draw_a_subject_twice() -> None:
    rows = pd.DataFrame({
        "id": ["a", "a", "b", "b", "c", "c"], "arm": ["A", "A", "A", "A", "B", "B"],
        "day": [1, 2] * 3, "v": [1, 2, 3, 5, 2, 4.0],
    })  # fmt: skip
    study = ts.subject_data(
        rows.drop_duplicates("id")[["id", "arm"]], id="id", by="arm",
        levels={"arm": {"A": "A", "B": "B", "Any": ["A", "B"]}},
    )  # fmt: skip
    plot = study.plot.lines(rows, "v", x="day")
    assert plot.numbers["group"].unique().tolist() == ["A", "B"]
    assert len(plot.numbers) == len(rows)
    assert "Any" not in plot._spec.groups
    # Its mean is something new, so that stays.
    numbers = study.plot.lines(rows, "v", x="day", stats="mean").numbers
    lines = numbers[numbers["statistic"] == "value"]
    assert len(lines) == len(rows) and "Any" not in set(lines["group"])
    assert "Any" in set(numbers["group"])
