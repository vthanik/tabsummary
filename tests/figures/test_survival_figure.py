"""Kaplan-Meier figure: its numbers against scipy, a count in pandas and the table."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts
from pilot import pilot
from scipy.stats import CensoredData, ecdf

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._measure import plain

rng = np.random.default_rng(3)
PEOPLE = pd.DataFrame(
    {
        "days": np.ceil(rng.exponential([200] * 60 + [420] * 60)).clip(max=600),
        "arm": ["Placebo"] * 60 + ["Drug"] * 60,
        "sex": ["Women", "Men"] * 60,
    }
)
PEOPLE["died"] = ((rng.random(120) < 0.8) & (PEOPLE["days"] < 600)).astype(int)
ARMS = ["Placebo", "Drug"]


def draw(data=PEOPLE, **more):
    said = {"time": "days", "event": {"died": 1}, "by": "arm", "levels": {"arm": ARMS}}
    return ts.plot.survival(data, **{**said, **more})


def outside(own):
    """The curve of Kaplan and Meier as scipy counts it."""
    return ecdf(CensoredData.right_censored(own["days"], own["died"] == 0)).sf


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def rows(plot):
    """The rows of numbers below, from the top: [name, number, number, ...]."""
    found: dict[int, list] = {}
    for t in plot._layout_of().texts:
        if t.part == "axis_table":
            found.setdefault(round(t.y), []).append((t.x, plain(t.line)))
    return [[s for _, s in sorted(found[y])] for y in sorted(found, reverse=True)]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_the_curves_equal_scipy(engine):
    plot = draw(PEOPLE if engine == "pandas" else pl.from_pandas(PEOPLE))
    lines = marks(plot, "lines")
    assert [m.group for m in lines] == ARMS
    for m in lines:
        own = PEOPLE[PEOPLE["arm"] == m.group]
        assert (m.x[0], m.y[0]) == (0, 100) and set(own["days"]) <= {*m.x}
        assert m.y == pytest.approx(100 * outside(own).evaluate(m.x))
        assert m.steps
    kind = pd.DataFrame if engine == "pandas" else pl.DataFrame
    assert isinstance(plot.numbers, kind) and isinstance(plot.results, kind)


def test_a_mark_stands_where_somebody_was_last_seen():
    lost = PEOPLE[PEOPLE["died"] == 0]
    for m in marks(draw(), "censored"):
        own = lost[lost["arm"] == m.group]
        assert sorted(m.x) == sorted(own["days"].unique())
        curve = outside(PEOPLE[PEOPLE["arm"] == m.group])
        assert m.y == pytest.approx(100 * curve.evaluate(m.x))


def test_at_risk_is_counted_just_before_the_day_and_events_until_it():
    day, died, arm = PEOPLE["days"], PEOPLE["died"], PEOPLE["arm"]
    # Days on which somebody died and somebody was lost: only these tell "before" from
    # "until".
    at = [
        0,
        *(int(day[(arm == a) & (died == d)].median()) for a in ARMS for d in (1, 0)),
    ]
    at = sorted({int(day[(day - t).abs().idxmin()]) if t else 0 for t in at})
    assert len(at) > 3 and all((day == t).any() for t in at[1:])
    plot = draw().layout(width=9).axis_table("at risk", "events", "censored", at=at)
    want = [
        [a, *(str(int(((arm == a) & here(t)).sum())) for t in at)]
        for here in (
            lambda t: day >= t,
            lambda t: (day <= t) & (died == 1),
            lambda t: (day <= t) & (died == 0),
        )
        for a in ARMS
    ]
    assert [r for r in rows(plot) if len(r) > 1] == want
    assert [r[0] for r in rows(plot) if len(r) == 1] == [
        "Number at risk", "Cumulative events", "Cumulative censored",
    ]  # fmt: skip


def test_the_width_never_decides_which_numbers_are_shown():
    wide, narrow = draw().layout(width=9), draw().layout(width=4)
    assert rows(wide) == rows(narrow)


def test_the_median_line_ends_where_half_are_left():
    drops = [m.x[0] for m in marks(draw(), "medians") if m.x[0] == m.x2[0]]
    want = []
    for arm in ARMS:
        curve = outside(PEOPLE[PEOPLE["arm"] == arm])
        want.append(curve.quantiles[curve.probabilities <= 0.5][0])
    assert drops == want
    assert marks(draw().medians(visible=False), "medians") == []


def test_a_wide_curve_does_not_make_wide_lines_to_the_median():
    """Seen in a picture: linewidth=3 gave a thick dotted line across the figure."""
    first, plot = draw(), draw()
    group = marks(first, "medians")[0].group
    plot = plot.group(group, color="red", linewidth=3, linestyle="dashed")
    across, down = [m for m in marks(plot, "medians") if m.group == group]
    looks = plot._looks()
    for m, color in ((across, None), (down, "red")):
        new = looks.look("medians", group, own=m.own)
        old = first._looks().look("medians", group, own=m.own)
        assert new == {**old, "color": color or old["color"]}
    assert looks.look("lines", group, own=marks(plot, "lines")[0].own)["linewidth"] == 3


def test_the_curve_of_the_events_is_the_rest():
    up, down = draw(curve="events"), draw()
    for a, b in zip(marks(up, "lines"), marks(down, "lines"), strict=True):
        assert a.y == pytest.approx(100 - b.y)
    assert "With the event (%)" in texts(up._layout_of())
    assert any("100% minus" in n for n in up.notes)


def test_a_curve_with_another_name_stops():
    with pytest.raises(InputError, match="curve= must be one of 'survival', 'events'"):
        draw(curve="deaths")


def test_the_bands_are_the_interval_of_the_statistic():
    own = PEOPLE[PEOPLE["arm"] == "Drug"]
    want = ts.stat.kaplan_meier(own["days"], own["died"])
    (band,) = [m for m in marks(draw().bands(), "bands") if m.group == "Drug"]
    known = np.isfinite(want.conf_low)
    assert band.y[known] == pytest.approx(100 * want.conf_low[known])
    assert band.y2[known] == pytest.approx(100 * want.conf_high[known])


def test_intervals_stand_at_the_ticks_and_beside_each_other():
    plot = draw().error_bars().x_axis(ticks=[150, 300])
    found = marks(plot, "error_bars")
    assert [m.x[0] for m in marks(draw().error_bars(times=[60]), "error_bars")] == [
        60,
        60,
    ]
    assert [[*m.x] for m in found] == [[150, 300]] * 2
    assert found[0].aside < 0 < found[1].aside


def test_printed_results_are_those_of_the_table():
    asked = "hazard ratio (ci)", "p-value"
    table = (
        ts.table(PEOPLE, one_row_per_subject=True, columns="arm", levels={"arm": ARMS})
        .add_survival(time="days", time_unit="days", event={"died": 1})
        .add_comparison(*asked, reference="Placebo")
    )
    cells = {name: [" ".join(c.split()) for c in row] for name, row in
             table.pages[0].rows}  # fmt: skip
    plot = draw().add_comparison(*asked, reference="Placebo")
    found = plot._spec.results.texts
    here = [found["", arm] for arm in ARMS]
    assert [c["median"] for c in here] == cells["Median (95% CI)"]
    assert here[1]["hazard ratio"] == cells["Hazard ratio (95% CI)"][1]
    assert here[1]["p-value"] == cells["p-value"][1]
    shown = texts(plot._layout_of())
    assert {*here[1].values()} <= {*shown}
    results = plot.results.set_index(["group", "statistic"])["value"]
    own = PEOPLE[PEOPLE["arm"] == "Drug"]
    curve = outside(own)
    assert results["Drug", "median"] == curve.quantiles[curve.probabilities <= 0.5][0]
    assert {"method", "versus", "panel"} <= {*plot.results.columns}


def test_a_finished_table_is_not_the_data_of_a_figure():
    table = ts.table(PEOPLE, one_row_per_subject=True, columns="arm").add_survival(
        time="days", time_unit="days", event={"died": 1}
    )
    says = r"survival\(\): a figure needs your data.*ts\.plot\.survival\(data"
    for more in ({}, {"time": "days", "event": {"died": 1}, "by": "arm"}):
        with pytest.raises(InputError, match=says):
            ts.plot.survival(table, **more)
    with pytest.raises(InputError, match=r"study\.plot\.boxplot"):
        ts.plot.boxplot(table, "days")


def test_a_decimal_comma_is_in_the_numbers_and_not_in_the_names():
    data = PEOPLE.assign(arm=PEOPLE["arm"].replace("Drug", "Drug 0.5 mg"))
    point = draw(data, levels=None)
    point = point.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    comma = point.formats(decimal_mark=",")
    legend = " ".join(texts(comma._layout_of(), "add_stats"))
    assert re.search(r"0,\d\d \(0,\d\d; 0,\d\d\)", legend) and "." not in legend
    assert "Drug 0.5 mg" in texts(comma._layout_of(), "legend")
    back = comma.formats(decimal_mark=".")
    assert back._bytes("svg") == point._bytes("svg")


def test_no_look_changes_an_estimate():
    plot = draw().add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    other = (
        plot.x_axis(limits=(0, 200), scale="linear").bands().font(fontsize=6)
        .layout(width=4).group("Drug", visible=False).axis_table("events")
    )  # fmt: skip
    pd.testing.assert_frame_equal(plot.results, other.results)
    pd.testing.assert_frame_equal(plot.numbers, other.numbers)


def test_limits_zoom_and_say_so():
    lost = PEOPLE[(PEOPLE["died"] == 0) & (PEOPLE["days"] > 200)]
    many = len(lost.groupby(["arm", "days"]))
    said = f"Outside the range of the axes: {many} symbols and a part of the lines."
    assert said in draw().x_axis(limits=(0, 200)).notes
    assert not [n for n in draw().notes if n.startswith("Outside")]


def test_panels_and_one_group():
    plot = draw(panels="sex")
    page = plot._layout_of()
    assert texts(page, "panel_labels") == ["Men", "Women"]
    assert faults(page) == []
    alone = draw(by=None, levels=None)._layout_of()
    assert texts(alone, "axis_table")[0] == "Number at risk"


def test_a_group_that_is_not_in_a_panel_has_zeros():
    data = PEOPLE[(PEOPLE["sex"] == "Women") | (PEOPLE["arm"] == "Drug")]
    plot = draw(data, panels="sex").axis_table(at=[0, 300])
    page = plot._layout_of()
    below = [t for t in page.texts if t.part == "axis_table" and t.panel == "Men"]
    names = {round(t.y): plain(t.line) for t in below if plain(t.line) in ARMS}
    zeros = [names[round(t.y)] for t in below if plain(t.line) == "0"]
    assert zeros == ["Placebo", "Placebo"]


@pytest.mark.parametrize(
    ("said", "says"),
    [
        ({"time": "day"}, "Did you mean 'days'"),
        ({"by": "arms"}, "Did you mean 'arm'"),
        ({"display_unit": "months"}, "time_unit"),
    ],
)
def test_wrong_words(said, says):
    with pytest.raises(InputError, match=says):
        draw(**said)


def test_the_key_of_the_censored_shows_the_symbol_that_is_drawn():
    """Another symbol for each group has no common key: a note explains it."""
    note = "Symbols on the curves = censored subjects."

    def key(plot):
        page = plot._layout_of()
        return [
            k.entry.own.get("marker") for k in page.keys if k.entry.part == "censored"
        ]

    both = draw().group("Placebo", marker="circle")
    assert key(both) == [] and note in both.notes
    assert "Censored" not in texts(both._layout_of())
    same = both.group("Drug", marker="circle")
    assert key(same) == ["o"] and note not in same.notes
    alone = both.group("Drug", visible=False)
    assert key(alone) == ["o"] and note not in alone.notes
    assert note not in both.censored(marker="plus").notes
    assert note not in both.censored(visible=False).notes


def test_the_curves_of_a_real_trial():
    a = pilot("adtte")
    plot = ts.plot.survival(
        a, time="AVAL", event={"CNSR": 0}, by="TRTA",
        time_unit="days",
    ).layout(width=9).axis_table(at=[0, 50, 100, 150])  # fmt: skip
    plot = plot.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    for m in marks(plot, "lines"):
        own = a[a["TRTA"] == m.group]
        own = pd.DataFrame({"days": own["AVAL"], "died": (own["CNSR"] == 0) * 1})
        assert m.y == pytest.approx(100 * outside(own).evaluate(m.x))
    want = [
        [arm, *(str(int((a.loc[a["TRTA"] == arm, "AVAL"] >= t).sum()))
                for t in (0, 50, 100, 150))]
        for arm in plot.numbers["group"].unique()
    ]  # fmt: skip
    assert rows(plot)[1:] == want
    assert faults(plot._layout_of()) == []


def test_another_unit_of_the_axis():
    plot = draw(time_unit="days", display_unit="months")
    (placebo, _) = marks(plot, "lines")
    last = PEOPLE.loc[PEOPLE["arm"] == "Placebo", "days"].max()
    assert placebo.x[-1] == pytest.approx(last / 30.4375)
    assert "Time (months)" in " ".join(texts(plot._layout_of()))


def test_one_subject_nobody_and_no_event():
    one = draw(PEOPLE[PEOPLE["died"] == 1].head(1), levels=None)
    assert faults(one._layout_of()) == []
    with pytest.warns(SummaryWarning, match="holds nothing"):
        nobody = draw(PEOPLE.head(0))
    assert nobody._bytes("png", 50)
    assert "No values" in " ".join(texts(nobody._layout_of()))
    assert "Events / N" not in texts(nobody._layout_of())
    with pytest.warns(SummaryWarning, match="never holds 1"):
        alive = draw(PEOPLE.assign(died=0))
    assert all({*m.y} == {100} for m in marks(alive, "lines"))


def test_a_subject_without_a_time_is_not_at_risk_and_a_note_says_so():
    lost = PEOPLE.astype({"days": float})
    lost.loc[[0, 1, 70], "days"] = np.nan
    plot = draw(lost)
    assert [r[1] for r in rows(plot) if len(r) > 1] == ["58", "59"]
    assert any("3" in n for n in plot.notes)


@pytest.mark.parametrize("many", [4, 8])
def test_each_of_many_groups_has_its_own_look(many):
    data = PEOPLE.assign(arm=[f"Group number {i % many}" for i in range(120)])
    plot = draw(data, levels=None)
    looks = [
        plot._looks().look("lines", m.group, own=m.own) for m in marks(plot, "lines")
    ]
    assert len({(k["color"], str(k["linestyle"])) for k in looks}) == many
    assert faults(plot._layout_of()) == []


def test_the_band_goes_on_to_the_end_of_the_curve():
    """At 0% there are no limits. R draws the last ones until then, and so do we."""
    plot = draw(PEOPLE.assign(died=1), by=None, levels=None).bands()
    (band,) = marks(plot, "bands")
    last = plot.numbers.iloc[-2:]
    assert band.x[-1] == PEOPLE["days"].max()
    assert np.isnan(last["conf_low"].iloc[1]), "the numbers say what is known"
    assert [band.y[-1], band.y2[-1]] == pytest.approx(
        [100 * last["conf_low"].iloc[0], 100 * last["conf_high"].iloc[0]]
    )


def test_the_statistics_can_be_chosen_ordered_renamed_and_left_out():
    plot = draw().add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    some = plot.add_stats("p-value", "events")
    said = " ".join(texts(some._layout_of()))
    assert said.index("p-value") < said.index("Events / N") < said.index("Hazard ratio")
    assert "Median" not in said
    assert [n for n in some.notes if n.startswith("p-value")]
    less = draw().add_comparison("p-value", reference="Placebo").add_stats("events")
    assert "Hazard ratio" not in " ".join(texts(less._layout_of()))
    assert not [n for n in less.notes if n.startswith("Hazard ratio")]
    none = plot.add_stats(visible=False)
    assert "Events / N" not in " ".join(texts(none._layout_of()))
    assert not [n for n in none.notes if n.startswith(("Hazard ratio", "p-value"))]
    other = " ".join(
        texts(plot.replace_text({"Events / N": "Deaths / N"})._layout_of())
    )
    assert "Deaths / N" in other and "Events / N" not in other


def test_no_note_about_an_interval_that_is_not_drawn():
    said = "Kaplan-Meier estimates with 95% CI (log-log method)."
    assert said in draw().notes  # the median has one
    assert said in draw().add_stats("events").bands().notes
    plain_ = draw().add_stats("events").notes
    assert said not in plain_ and "Kaplan-Meier estimates." in plain_


def test_curves_are_compared_with_one_group():
    three = PEOPLE.assign(arm=["Placebo", "Low", "High"] * 40)
    plot = draw(three, levels=None)
    with pytest.raises(InputError, match=r"Write \.add_comparison"):
        plot.add_stats("p-value").notes  # noqa: B018
    with pytest.raises(InputError, match="there is no group 'all pairs'"):
        plot.add_comparison("p-value", reference="all pairs")


def test_a_figure_without_its_event_asks_for_it():
    with pytest.raises(InputError, match="name the variables"):
        ts.plot.survival(PEOPLE, time="days")


def test_a_group_with_subjects_of_the_reference_is_not_compared():
    plot = draw(
        total="Everybody", levels={"arm": and_joined(ARMS, "Any", ARMS)}
    ).add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    known = plot.results[plot.results["statistic"] == "hazard ratio"]
    assert {*known["group"]} == {"Drug"}
    said = "Not compared with Placebo, because of common subjects: Any, Everybody."
    assert said in plot.notes
    assert not any(
        "common subjects" in n
        for n in draw()
        .add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
        .notes
    )
    assert said not in plot.add_stats(visible=False).notes


def test_the_symbol_of_the_censored_and_its_word():
    plus = draw().censored(marker="plus")
    assert {plus._looks().look("censored", m.group, own=m.own)["marker"]
            for m in marks(plus, "censored")} == {"P"}  # fmt: skip
    word = texts(draw().replace_text({"Censored": "Lost"})._layout_of())
    assert "Lost" in word and "Censored" not in word
    assert "Censored" not in texts(draw().censored(visible=False)._layout_of())


def test_an_error_names_the_words_of_the_figure():
    """The question is one of a table, but its words are not those of a figure."""
    twice = pd.concat([PEOPLE.assign(kind="A"), PEOPLE.assign(kind="B")])
    twice["subject"] = [*range(len(PEOPLE))] * 2
    with pytest.raises(InputError) as said:
        draw(twice, id="subject")
    assert "panels=" in str(said.value)
    assert "within=" not in str(said.value) and "unit=" not in str(said.value)
    assert len(draw(twice, id="subject", panels="kind")._spec.panels) == 2
    with pytest.raises(InputError, match="panels=: there is no variable 'kinds'"):
        draw(twice, id="subject", panels="kinds")


def test_a_note_says_only_what_is_missing():
    data = PEOPLE.assign(died=PEOPLE["died"].replace(0, np.nan))
    data.loc[:2, "days"] = np.nan
    assert "Excluded: 3 subjects with missing time." in draw(data, empty="no").notes


def test_a_figure_without_curves_has_no_times_for_its_intervals():
    data = pd.DataFrame({"g": ["A", "B"], "v": [1, 2], "lo": [0, 1], "hi": [2, 3]})
    plot = ts.plot.forest(data, label="g", estimate="v", conf_low="lo", conf_high="hi")
    with pytest.raises(InputError, match="has its interval already"):
        plot.error_bars(times=[1])


def corner_of_the_key(plot):
    """Where the word Censored stands in the first plot, from (0, 0) to (1, 1)."""
    page = plot._layout_of()
    word = next(t for t in page.texts if "".join(r.text for r in t.line) == "Censored")
    p = page.plots[0]
    return (word.x - p.left) / p.wide, (word.y - p.bottom) / p.high


def test_the_key_of_the_censored_stands_at_the_beginning_of_the_axes():
    x, y = corner_of_the_key(draw())
    assert 0 < x < 0.2 and 0 < y < 0.15
    x, y = corner_of_the_key(draw(curve="events"))
    assert 0 < x < 0.2 and 0.85 < y < 1, "the curves start at 0, 0"
    x, y = corner_of_the_key(draw(panels="sex"))
    assert 0 < x < 0.4 and 0 < y < 0.3


def test_the_key_beside_the_axes_belongs_to_its_symbols():
    """`.legend()` does not move it, so it does not have that name."""
    page = draw()._layout_of()
    (key,) = (k for k in page.keys if k.entry.part == "censored")
    assert key.part == "censored" and "Censored" in texts(page, "censored")
    assert "Censored" not in texts(page, "legend")


def test_the_key_of_the_censored_covers_nothing():
    """If a corner is taken, the legend explains the symbol."""
    y = corner_of_the_key(draw().add_refline(y=5))[1]
    assert not 0 < y < 0.15, "a line lies there"
    page = draw().legend("lower left").add_stats(visible=False)._layout_of()
    keys = [k for k in page.keys if k.entry.part == "censored"]
    assert len(keys) == 1 and not faults(page)
    assert "Censored" not in texts(draw().legend(visible=False)._layout_of())
