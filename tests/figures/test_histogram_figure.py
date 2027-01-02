"""Histogram: the bars against a count in pandas, the curves against R."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
PEOPLE = pd.read_csv(ROOT / "data" / "plot_people.csv")
R = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
ARMS = ["Placebo", "Low dose", "High dose"]


def draw(data=PEOPLE, x="age", **more):
    said = {"id": "id", "by": "group", "levels": {"group": ARMS}}
    return ts.plot.histogram(data, x, **{**said, **more})


def one(data=PEOPLE, x="age", **more):
    return ts.plot.histogram(data, x, **more)


def marks(plot, part):
    """By panel: the marks of a part that are drawn."""
    return {
        p.panel.name: [m for m in p.marks if m.part == part]
        for p in plot._layout_of().plots
    }


def bars(plot, panel=""):
    (m,) = marks(plot, "bars")[panel]
    ends = zip(m.x.round(9).tolist(), m.x2.round(9).tolist(), strict=True)
    assert not m.y.any()  # all stand on zero
    return dict(zip(ends, m.y2.tolist(), strict=True))


def counted(values, edges):
    """How many lie in each bar, with the left end and without the right one."""
    found = pd.cut(values, sorted({e for pair in edges for e in pair}), right=False)
    return {(i.left, i.right): n for i, n in found.value_counts().items() if n}


# ---- the counts


def test_the_bars_are_the_counts_of_pandas():
    plot = draw(binwidth=5)
    assert [*marks(plot, "bars")] == ARMS
    for arm in ARMS:
        ages = PEOPLE.loc[PEOPLE["group"] == arm, "age"]
        found = bars(plot, arm)
        want = {k: 100 * n / len(ages) for k, n in counted(ages, found).items()}
        assert found == pytest.approx(want)
        assert sum(found.values()) == pytest.approx(100)


def test_the_heading_says_how_many_and_the_name_is_the_group():
    plot = draw()
    sizes = PEOPLE["group"].value_counts()
    assert texts(plot._layout_of(), "panel_labels") == [
        f"{a} (n = {sizes[a]})" for a in ARMS
    ]
    assert plot.x_axis(ticks=[60, 80], panel="Placebo").add_refline(
        x=65, panel="Placebo"
    )
    new = plot.replace_text({"Placebo": "Control"})
    assert texts(new._layout_of(), "panel_labels")[0].startswith("Control (n = ")


def test_numbers_of_subjects():
    plot = one(stats="n", binwidth=4)
    found = bars(plot)
    assert found == counted(PEOPLE["age"], found)
    assert "Number of subjects" in texts(plot._layout_of(), "axis_labels")


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_numbers_hold_every_bar_also_the_empty_ones(engine):
    data = pd.DataFrame({"x": [1.0, 2, 2, 9], "g": list("aabb")})
    data = data if engine == "pandas" else pl.from_pandas(data)
    found = one(data, "x", by="g", binwidth=2).numbers
    assert type(found) is type(data)
    rows = found.to_dict("records") if engine == "pandas" else found.to_dicts()
    assert [r["n"] for r in rows if r["group"] == "a"] == [1, 1, 0, 0, 0]
    assert [r["n"] for r in rows if r["group"] == "b"] == [0, 1, 0, 0, 1]
    assert [(r["from"], r["to"]) for r in rows[:2]] == [(0, 2), (2, 4)]
    assert {r["N"] for r in rows} == {2} and rows[0]["percent"] == 50


def test_results_hold_the_statistics_of_each_group():
    found = draw().results
    ages = PEOPLE.loc[PEOPLE["group"] == "Placebo", "age"]
    own = found[found["group"] == "Placebo"].set_index("statistic")["value"]
    assert own["n"] == len(ages) and own["missing"] == 0
    assert own["mean"] == pytest.approx(ages.mean())
    assert own["sd"] == pytest.approx(ages.std())
    assert own["median"] == ages.median()


# ---- the edges


def test_all_groups_have_the_same_bars_and_axes():
    page = draw()._layout_of()
    for which in ("x", "y"):
        ends = {
            (getattr(p, which).scale.low, getattr(p, which).scale.high)
            for p in page.plots
        }
        assert len(ends) == 1
    steps = {round(float(w), 9) for p in page.plots for m in p.marks
             if m.part == "bars" for w in m.x2 - m.x}  # fmt: skip
    assert len(steps) == 1


def test_a_bar_for_each_whole_number_stands_around_it():
    plot = one(binwidth=1, stats="n")
    ages = PEOPLE["age"].value_counts()
    assert bars(plot) == {(a - 0.5, a + 0.5): n for a, n in ages.items()}
    assert "Each bar = one integer value." in " ".join(plot.notes)


@pytest.mark.parametrize(
    ("values", "width"),
    [(np.arange(0, 100), 10), (np.arange(0, 1, 0.001), 0.1), ([5.0, 5.0, 5.0], 1)],
)
def test_the_width_is_a_round_number(values, width):
    ((a, b), *_) = bars(one(pd.DataFrame({"x": values}), "x"))
    assert b - a == pytest.approx(width)


def test_a_value_at_the_edge_counts_once_and_at_its_right():
    table = pd.DataFrame({"x": [0.1, 0.2, 0.3, 0.6, 0.7]})
    for width in (0.1, 0.3):
        plot = one(table, "x", binwidth=width, stats="n")
        assert plot.numbers["n"].sum() == 5
    assert plot.numbers["n"].tolist() == [2, 1, 2]


# ---- dates


def test_a_bar_for_each_month_of_a_calendar():
    days = pd.to_datetime(["2024-01-01", "2024-01-31", "2024-02-01", "2024-04-30"])
    plot = one(pd.DataFrame({"day": days}), "day", binwidth="month", stats="n")
    assert plot.numbers["n"].tolist() == [2, 1, 0, 1]
    first = plot.numbers["from"].tolist()
    assert [pd.Timestamp(d).date() for d in first] == [
        dt.date(2024, m, 1) for m in (1, 2, 3, 4)
    ]
    assert "Each bar = 1 month." in " ".join(plot.notes)
    assert "Jan" in " ".join(texts(plot._layout_of(), "tick_labels"))
    assert plot.results["statistic"].tolist() == ["n", "missing"]


@pytest.mark.parametrize("width", ["week", "2 weeks", 10, "3 months", "year", None])
def test_every_day_is_in_a_bar(width):
    days = pd.date_range("2023-03-05", periods=400)
    plot = one(pd.DataFrame({"day": days}), "day", binwidth=width, stats="n")
    assert plot.numbers["n"].sum() == 400
    assert faults(plot._layout_of()) == []


# ---- the curves


@pytest.mark.parametrize("kind", ["normal", "kernel"])
@pytest.mark.parametrize("stats", ["percent", "n"])
def test_the_curves_are_those_of_r(kind, stats):
    plot = one(curve=kind, stats=stats, binwidth=5)
    (m,) = marks(plot, "lines")[""]
    scale = 5 * (100 if stats == "percent" else len(PEOPLE))
    mine = R[(R["figure"] == "age") & (R["group"] == "") & (R["stat"] == kind)]
    assert len(mine) > 3
    for at, value in zip(mine["at"], mine["value"], strict=True):
        found = np.interp(float(at), m.x, m.y)
        assert found == pytest.approx(scale * float(value), rel=2e-4)
    assert (m.x[0], m.x[-1]) == (PEOPLE["age"].min(), PEOPLE["age"].max())


def test_the_curve_is_a_part_with_its_note():
    plot = one(curve="normal")
    says = "Line = normal curve with the mean and SD of the values."
    assert says in " ".join(plot.notes)
    hidden = plot.lines(visible=False)
    assert says not in " ".join(hidden.notes) and marks(hidden, "lines")[""] == []
    assert plot.lines(color="red", linewidth=2)
    kernel = one(curve="kernel")
    row = kernel.results.set_index("statistic").loc["bandwidth"]
    want = R[(R["figure"] == "age") & (R["stat"] == "bandwidth")]["value"].item()
    assert row["value"] == pytest.approx(float(want))
    assert "Silverman" in row["method"]


def test_the_color_of_a_group_is_for_its_bars_not_for_the_curve():
    plot = draw(curve="normal").group("Placebo", color="orange")
    colors = {}
    for part in ("bars", "lines"):
        (m,) = marks(plot, part)["Placebo"]
        look = plot._looks().look(part, "Placebo", "Placebo", own=m.own)
        colors[part] = look.get("color")
    assert colors["bars"] == "orange" != colors["lines"]


def test_a_group_without_a_shape_has_no_curve():
    table = pd.DataFrame({"x": [1, 2, 3, 4, 7, 7], "g": list("aaaabb")})
    plot = one(table, "x", by="g", curve="kernel")
    assert "No line for 1 group with fewer than 2 distinct values." in plot.notes
    assert marks(plot, "lines")["b"] == []


def test_lines_without_a_curve_say_what_to_write():
    with pytest.raises(InputError, match='curve="normal"'):
        draw().lines(color="red")


# ---- what is not shown


def test_what_cannot_be_seen_is_counted():
    plot = draw(binwidth=5).x_axis(limits=(60, None))
    young = int((PEOPLE["age"] < 60).sum())
    assert f"Outside the range of the axes: {young} values" in " ".join(plot.notes)
    shown = plot.numbers.query("group == 'Placebo'")["percent"].sum()
    assert shown == pytest.approx(100)  # the view changes, not the counts
    some = PEOPLE.assign(age=PEOPLE["age"].where(PEOPLE.index % 10 > 0))
    assert any("26 with no value" in n for n in draw(some).notes)


def test_an_empty_selection_is_a_figure():
    plot = draw(PEOPLE.head(0))
    assert "No values" in texts(plot._layout_of())
    assert faults(plot._layout_of()) == []


# ---- panels


def test_panels_and_groups():
    plot = draw(panels="sex", binwidth=5)
    sizes = PEOPLE.groupby(["group", "sex"]).size()
    assert texts(plot._layout_of(), "panel_labels") == [
        f"{s}, {g} (n = {sizes[g, s]})" for g in ARMS for s in "FM"
    ]
    page = plot._layout_of()
    assert [(p.row, p.column) for p in page.plots] == [
        (r, c) for r in range(3) for c in range(2)
    ]
    assert plot.x_axis(ticks=[60, 80], panel="F, Placebo")


def test_a_row_of_plots_belongs_together_also_with_many_panels():
    table = PEOPLE.assign(site=[f"Site {i % 5}" for i in PEOPLE.index])
    page = draw(table, panels="site")._layout_of()
    rows = {}
    for p in page.plots:
        rows.setdefault(p.row, set()).add(p.panel.name.partition(",")[0])
    assert len(rows) == 5 and all(len(names) == 1 for names in rows.values())


def test_groups_stand_below_each_other_until_somebody_says_how():
    plot = draw()
    assert {p.column for p in plot._layout_of().plots} == {0}
    assert {p.row for p in plot.layout(columns=3)._layout_of().plots} == {0}


def test_many_groups_do_not_make_a_tower():
    table = PEOPLE.assign(group=[f"Dose {i % 12 + 1} mg" for i in PEOPLE.index])
    page = draw(table, levels=None)._layout_of()
    assert len(page.plots) == 12 and page.height < 9.5 * 72
    assert faults(page) == []


def test_a_study_and_its_names():
    study = ts.subject_data(
        pl.from_pandas(PEOPLE), id="id", by="group", levels={"group": ARMS}
    )
    plot = study.plot.histogram("age", binwidth=5)
    assert bars(plot, "Low dose") == bars(draw(binwidth=5), "Low dose")


def test_a_total_and_a_joined_group_are_panels():
    plot = draw(
        total="Everybody", levels={"group": and_joined(ARMS, "Any dose", ARMS[1:])}
    )
    names = [p.panel.name for p in plot._layout_of().plots]
    assert names == [*ARMS, "Any dose", "Everybody"]


# ---- methods


def test_own_things_can_be_put_in():
    plot = one(binwidth=5, curve="normal")
    line = pd.DataFrame({"age": [55, 85], "y": [5, 5]})
    more = plot.add_line(line, x="age", y="y", label="Expected")
    assert "Expected" in texts(more._layout_of(), "legend")
    assert faults(more.add_refline(x=65, label="65 years")._layout_of()) == []
    for where in ("lines", "right", "upper right"):
        for start, says in (
            (plot, "nothing that a legend could explain"),
            (draw(curve="normal"), "each group has its own panel"),
        ):
            with pytest.warns(ts.SummaryWarning, match=says):
                page = start.legend(where)._layout_of()
            assert faults(page) == []


def test_a_reference_line_lies_on_the_bars():
    """Seen in a picture: the bars covered it, and only its text was left."""
    page = one().add_refline(x=70)._layout_of()
    (line,) = [s for s in page.strokes if s.part == "reflines"]
    assert not line.behind


def test_a_bar_beyond_the_limits_leaves_no_stub():
    """Seen in a picture: the next bar began in the last two points of the plot."""
    seen = {}
    plot = one(binwidth=5).x_axis(limits=(65, 85))
    plot = plot.customize(lambda figure, ax: seen.update(bars=[*ax.patches]))
    plot._bytes("png")
    plot = plot._layout_of().plots[0]
    for bar in seen["bars"]:
        inside = bar.get_x() >= 65 and bar.get_x() + bar.get_width() <= 85
        box = bar.get_clip_box().transformed(bar.figure.dpi_scale_trans.inverted())
        # The last bar inside has a whole line at its end.
        assert box.x1 * 72 == pytest.approx(plot.left + plot.wide + 2 * inside)
    assert len(seen["bars"]) == 8


@pytest.mark.parametrize("size", [5, 12])
@pytest.mark.parametrize("wide", [3.5, 7.2])
def test_every_text_has_its_place(size, wide):
    long = {"age": "Age at the first visit of the study, in completed years"}
    table = PEOPLE.assign(
        group=PEOPLE["group"] + " of the new combination, twice daily"
    )
    for more in ({}, {"panels": "sex"}, {"curve": "kernel", "stats": "n"}):
        plot = draw(table, levels=None, labels=long, **more)
        page = plot.font(fontsize=size).layout(width=wide)._layout_of()
        assert faults(page) == []


@pytest.mark.parametrize("n", [1, 2, 30])
@pytest.mark.parametrize("kind", ["normal", "kernel"])
def test_few_values(n, kind):
    plot = draw(PEOPLE.head(n), curve=kind)
    assert faults(plot._layout_of()) == []


# ---- errors


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"binwidth": 0}, "how wide a bar is"),
        ({"binwidth": True}, "how wide a bar is"),
        ({"binwidth": "month"}, "how wide a bar is"),
        ({"binwidth": 0.01}, "3800 bars"),
        ({"curve": "line"}, "curve"),
        ({"stats": "mean"}, "stats"),
        ({"x": "agee"}, "age"),
        ({"x": None}, "variable with the values"),
        ({"x": "sex"}, "sex"),
        ({"panels": ["sex"]}, "one variable"),
    ],
)
def test_errors_of_the_call_say_what_to_write(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_the_width_of_a_bar_of_dates():
    days = pd.DataFrame({"day": pd.date_range("2024-01-01", periods=9)})
    with pytest.raises(InputError, match='write "day", "week", "month"'):
        one(days, "day", binwidth="fortnight")


def test_errors_of_the_axes_say_why():
    with pytest.raises(InputError, match="logarithm"):
        draw().x_axis(scale="log")
    with pytest.raises(InputError, match="has no 0"):
        draw().y_axis(scale="log")
    with pytest.raises(InputError, match="limits= must hold 0"):
        draw().y_axis(limits=(5, 20))


def test_two_rows_of_a_subject_are_an_error_with_our_words():
    twice = pd.concat([PEOPLE, PEOPLE])
    with pytest.raises(InputError, match=re.escape("panels=")) as error:
        draw(twice)
    assert "time=" not in str(error.value)


def test_a_column_that_is_missing_or_wrong_names_the_argument():
    with pytest.raises(InputError, match=r"name the variable with the values, x="):
        one(x=None)
    with pytest.raises(InputError, match=r"^x=: there is no variable 'agee'"):
        one(x="agee")
    with pytest.raises(InputError, match=r"^y=: there is no variable 'agee'"):
        ts.plot.boxplot(PEOPLE, "agee")


DAYS = ["2024-01-05", "2024-02-10", "2024-03-01", "2024-05-20", "2024-08-15",
        "2025-01-03"]  # fmt: skip


@pytest.mark.parametrize(
    ("said", "first", "length"),
    [("week", "2024-01-01", 7), ("2 weeks", "2024-01-01", 14), (30, "2024-01-05", 30)],
)
def test_where_the_bars_of_dates_begin(said, first, length):
    found = one(pd.DataFrame({"day": pd.to_datetime(DAYS)}), "day", binwidth=said)
    found = found.numbers
    assert str(found["from"][0].date()) == first
    assert {d.days for d in found["to"] - found["from"]} == {length}
    assert found["n"].sum() == len(DAYS)


def test_a_bar_says_its_dates_to_the_mouse():
    plot = one(pd.DataFrame({"day": pd.to_datetime(DAYS)}), "day", binwidth="month")
    (m,) = marks(plot, "bars")[""]
    assert m.texts[0] == "2024-01-01 to below 2024-02-01: 1 of 6"


def test_a_text_is_no_date():
    with pytest.raises(InputError, match=r"pd\.to_datetime\(.*str\.to_date\(\)"):
        one(pd.DataFrame({"day": DAYS}), "day")
