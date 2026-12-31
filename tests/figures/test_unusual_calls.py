"""Data and calls that are odd but happen, and what the figures do with them.

What no test here sees: a word of another tool that nobody thought of.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
import pytest
from looking import texts
from test_every_figure import EVENTS, FIGURES, LIVER, OTHERS, PEOPLE, VISITS

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

MEANS = VISITS.groupby(["arm", "week"], as_index=False)["y"].agg(
    mean="mean", low="min", high="max", n="size"
)
NAMED = VISITS.assign(visit=VISITS["week"].map({0: "BL", 4: "W4", 8: "W8"}))


def marks(plot: Any, part: str) -> list[Any]:
    return [m for p in plot._layout_of().plots for m in p.marks if m.part == part]


def words(plot: Any) -> list[str]:
    return [*texts(plot._layout_of())]


# ---- values without a place on an axis


NUMBERS = {
    "bland_altman": "x", "boxplot": "y", "concentration": "y", "dose_response": "y",
    "ecdf": "x", "histogram": "x", "hys_law": "value", "lines": "y", "means": "y",
    "pairs": "x", "qq": "x", "roc": "x", "scatter": "x", "spider": "y",
    "waterfall": "change",
}  # fmt: skip


@pytest.mark.parametrize("name", NUMBERS)
def test_an_infinite_value_counts_as_missing(name: str) -> None:
    column = NUMBERS[name]
    over_time = name in ("concentration", "lines", "means", "spider")
    data = LIVER if name == "hys_law" else VISITS if over_time else PEOPLE
    data = data.astype({column: float})
    with_inf, with_nan = data.copy(), data.copy()
    with_inf.loc[3, column], with_nan.loc[3, column] = np.inf, np.nan
    with pytest.warns(SummaryWarning, match=f"{column}: 1 value is infinite"):
        plot = FIGURES[name](with_inf)
    want = FIGURES[name](with_nan)
    pd.testing.assert_frame_equal(plot.numbers, want.numbers)
    assert plot.notes == want.notes
    plot._layout_of()


@pytest.mark.parametrize("fit", ["linear", "loess"])
def test_a_fitted_line_leaves_out_infinite_values(fit: str) -> None:
    data = PEOPLE.copy()
    data.loc[[3, 4], "x"] = np.inf, -np.inf
    with pytest.warns(SummaryWarning, match="x: 2 values are infinite and count"):
        plot = ts.plot.scatter(data, "x", "y", id="id", fit=fit)
    assert "2 of 60 subjects are not shown: 2 with missing x." in plot.notes


@pytest.mark.parametrize("correlation", ["pearson", "spearman"])
def test_a_correlation_counts_only_pairs_of_numbers(correlation: str) -> None:
    data = PEOPLE.copy()
    data.loc[3, "x"] = np.inf
    with pytest.warns(SummaryWarning, match="infinite"):
        plot = ts.plot.heatmap(data, ["x", "y"], id="id", correlation=correlation)
    row = plot.numbers.query("row != column").iloc[0]
    known = data.drop(index=3)
    assert row["n"] == 59
    assert row["value"] == pytest.approx(known["x"].corr(known["y"], correlation))


# ---- statistics


def test_the_percent_of_events_and_of_censored_are_two_rows() -> None:
    found = FIGURES["survival"]().results.query("group == 'Arm A'")
    found = found.set_index("statistic")["value"]
    arm = PEOPLE[PEOPLE["arm"] == "Arm A"]
    share = 100 * (arm["end"] == 1).mean()
    assert found["events percent"] == pytest.approx(share)
    assert found["censored percent"] == pytest.approx(100 - share)


def test_each_score_can_have_its_own_direction() -> None:
    data = PEOPLE.assign(good=-PEOPLE["x"])

    def area(**more: Any) -> dict[str, float]:
        plot = ts.plot.roc(data, ["x", "good"], event={"ill": "yes"}, id="id", **more)
        rows = plot.results.query("statistic == 'area'")
        return dict(zip(rows["group"], rows["value"], strict=True))

    with pytest.warns(SummaryWarning, match=r'event_when=\{"good": "low"\}'):
        wrong = area()
    right = area(event_when={"good": "low"})
    assert right["good"] == pytest.approx(1 - wrong["good"])
    assert right["good"] == pytest.approx(right["x"])
    with pytest.raises(InputError, match="event_when"):
        area(event_when={"bad": "low"})


def test_the_reference_is_named_if_its_curve_is_hidden() -> None:
    plot = FIGURES["survival"](compare="Arm A")
    assert "Reference group: Arm A." not in plot.notes
    plot = plot.group("Arm A", visible=False)
    assert "Reference group: Arm A." in plot._layout_of().notes


def test_limits_below_zero_are_no_ratio() -> None:
    data = pd.DataFrame({"who": ["A"], "hr": [0.8], "lo": [-0.2], "hi": [1.6]})
    with pytest.raises(InputError, match="or a limit is below 0"):
        ts.plot.forest(data, label="who", estimate="hr", low="lo", high="hi")


# ---- axes and numbers below them


def test_the_axis_is_as_long_as_the_listed_ticks_need() -> None:
    plot = FIGURES["boxplot"]().y_axis(ticks=[0, 50, 100], format=",")
    assert {"0", "50", "100"} <= {*words(plot)}
    cut = FIGURES["boxplot"]().y_axis(ticks=[0, 25, 100], limits=(0, 50))
    assert "100" not in words(cut)


def test_a_visit_gets_another_name_by_its_name_and_not_by_a_number() -> None:
    plot = ts.plot.means(NAMED, "y", x="visit", by="arm", id="id",
                         levels={"visit": ["BL", "W4", "W8"]})  # fmt: skip
    found = words(plot.x_axis(ticks={"Baseline": "BL", "Week 8": "W8"}))
    assert {"Baseline", "Week 8"} <= {*found} and "W4" not in found
    for wrong in ({"Baseline": 1}, {"BL": "Baseline"}):
        with pytest.raises(InputError, match="this axis shows names"):
            plot.x_axis(ticks=wrong)


def test_numbers_of_the_user_stand_at_their_own_places() -> None:
    own = ts.plot.Figure(MEANS, x="week", by="arm").add_line(y="mean")
    counts = MEANS.assign(n=[*range(51, 60)])
    want = {str(n) for n in counts["n"]}
    plot = own.x_axis(ticks=[0, 3, 6, 9]).add_table(counts, text="n")
    assert want <= {*words(plot)}
    some = plot.axis_table(at=[0, 8])
    assert {*words(some)} & want == {"51", "53", "54", "56", "57", "59"}


@pytest.mark.parametrize("line_first", [True, False])
def test_points_and_their_line_move_aside_together(line_first: bool) -> None:
    own = ts.plot.Figure(MEANS, x="week", by="arm")
    if line_first:
        own = own.add_line(y="mean")
    own = own.add_points(y="mean", low="low", high="high")
    if not line_first:
        own = own.add_line(y="mean")
    moved = {
        part: {m.group: m.aside for m in marks(own, part)}
        for part in ("lines", "points", "intervals")
    }
    assert moved["lines"] == moved["points"] == moved["intervals"]
    assert len({*moved["lines"].values()}) == 3


# ---- bars, arrows and legends


def swimmer(**more: Any) -> Any:
    return ts.plot.swimmer(PEOPLE.head(12), "days", id="id", ongoing={"end": 0}, **more)


def test_a_bar_that_is_cut_has_no_arrow_of_an_ongoing_one() -> None:
    plot = swimmer().x_axis(limits=(0, 150))
    ongoing = PEOPLE.head(12).query("end == 0")
    assert sum(len(m.x) for m in marks(plot, "arrows")) == len(ongoing)
    assert any(n.startswith("A bar that touches") for n in plot._layout_of().notes)
    assert not any(n.startswith("A bar that") for n in swimmer()._layout_of().notes)


def test_the_arrow_of_ongoing_is_always_explained() -> None:
    assert "Ongoing (4)" in words(swimmer())


def test_the_legend_of_several_pictures_says_what_it_counts() -> None:
    said = "The numbers in the legend are those of all pictures."
    assert said in swimmer(per_page=6)._pages()[1]._layout_of().notes
    assert said not in swimmer().notes


def test_the_title_goes_to_the_first_names_of_the_legend() -> None:
    found = words(swimmer(color="stage").legend(title="Disease stage"))
    assert {"Disease stage", "Events"} <= {*found} and "stage" not in found


def test_a_legend_over_bars_warns() -> None:
    plot = FIGURES["bars"]().y_axis(limits=(0, 40))
    with pytest.warns(SummaryWarning, match=r"covers part of the data \(bars\)"):
        plot.legend("upper left")._layout_of()


def test_a_legend_without_anything_to_explain_warns() -> None:
    plot = FIGURES["histogram"]().legend("upper right")
    with pytest.warns(SummaryWarning, match="each group has its own panel"):
        plot._layout_of()
    # What is put in later has a name.
    own = ts.plot.Figure(MEANS, x="week").legend("top")
    own.add_line(y="mean", by="arm")._layout_of()


def test_the_look_of_a_line_that_is_not_there_is_an_error() -> None:
    curves = FIGURES["survival"]()
    with pytest.raises(InputError, match=r"has no reflines.*\.medians\("):
        curves.reflines(color="red")
    with pytest.raises(InputError, match=r"add_shading\(x="):
        curves.shading(color="red")
    curves.add_refline(x=50).reflines(color="red")._layout_of()
    curves.theme(ts.plot.Theme().reflines(color="red"))._layout_of()
    ts.plot.forest(
        pd.DataFrame({"who": ["A"], "hr": [0.8], "lo": [0.5], "hi": [1.6]}),
        label="who", estimate="hr", low="lo", high="hi",
    ).reflines(color="red")  # fmt: skip


def test_the_interval_of_a_bar_stays_black() -> None:
    plot = FIGURES["bars"](confidence=0.95).intervals()
    plot = plot.group("Arm A", color="gray")
    looks, (one, *_) = plot._looks(), marks(plot, "intervals")
    seen = {**one.own, **looks.look("intervals", "Arm A", own=one.own)}
    assert seen["color"] == one.own["color"]
    bar = marks(plot, "bars")[0]
    assert looks.look("bars", "Arm A", own=bar.own)["color"] == "gray"


def test_missing_cells_need_the_kind_that_gets_a_color() -> None:
    plot = OTHERS["missing"]()
    with pytest.raises(InputError, match="group='No value'"):
        plot.cells(color="red")
    plot.cells(color="red", group="No value")._layout_of()


# ---- words of other tools


@pytest.mark.parametrize(
    ("name", "word", "says"),
    [
        ("histogram", "bins", "Write binwidth="),
        ("bars", "orientation", "Write horizontal=True"),
        ("survival", "hue", "Write by="),
        ("survival", "strata", r"\.compare\("),
        ("survival", "figsize", r"\.layout\(width=6\)"),
        ("survival", "title", r"\.title\("),
        ("survival", "ax", "combine"),
        ("survival", "evnt", "Did you mean 'event'"),
    ],
)
def test_a_word_of_another_tool_is_answered_with_ours(
    name: str, word: str, says: str
) -> None:
    with pytest.raises(InputError, match=says):
        FIGURES[name](**{word: 1}) if name != "bars" else ts.plot.bars(
            EVENTS, "term", **{word: 1}
        )


def test_words_of_other_tools_name_words_that_exist() -> None:
    import inspect

    from tabsummary.plot._foreign import _ASKED

    known = {
        k for n in ts.plot.__all__ if inspect.isfunction(f := getattr(ts.plot, n))
        for k in inspect.signature(f).parameters
    }  # fmt: skip
    assert {ours.partition("=")[0] for ours in _ASKED.values()} <= known


@pytest.mark.parametrize(
    ("draw", "says"),
    [
        (lambda: FIGURES["boxplot"]().boxes(width=1), "linewidth= is the width"),
        (lambda: FIGURES["means"]().points(size=2), "Write markersize="),
        (lambda: FIGURES["means"]().group("Arm A", label="A"), r"\.texts\("),
        (lambda: swimmer().texts({"Ongoing": "On"})._layout_of(), r"'Ongoing \(4\)'"),
        (lambda: ts.plot.combine([OTHERS["flow"]()], letters="lower"), "letters="),
    ],
)
def test_an_error_says_what_to_write(draw: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw()


def test_a_theme_and_combined_figures_say_where_a_method_belongs() -> None:
    with pytest.raises(AttributeError, match=r"A theme has no \.x_axis"):
        ts.plot.Theme().x_axis(label="a")
    both = ts.plot.combine([FIGURES["qq"](), FIGURES["ecdf"]()], letters="a")
    with pytest.raises(AttributeError, match="Change each figure first"):
        both.font("Arial")
    assert not hasattr(both, "nothing")


def test_small_letters_name_the_figures() -> None:
    parts = [FIGURES["qq"](), FIGURES["ecdf"]()]
    assert ts.plot.combine(parts, letters="a").alt.startswith("a: ")
    assert ts.plot.combine(parts, letters=True).alt.startswith("A: ")


def test_text_for_the_mathematics_of_matplotlib_warns() -> None:
    plot = FIGURES["qq"]()
    with pytest.warns(SummaryWarning, match=r"tr\.markdown"):
        plot.y_axis(label="BMI (kg/$m^2$)")._layout_of()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        plot.y_axis(label="Cost ($), from $5 to $9")._layout_of()
