"""Kaplan-Meier: curves against scipy, numbers at risk against a count in pandas."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pilot import pilot
from reading import check_readable, drawn, words
from scipy.stats import CensoredData, ecdf

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

rng = np.random.default_rng(3)
PEOPLE = pd.DataFrame(
    {
        "time": np.ceil(rng.exponential([200] * 60 + [420] * 60)).clip(max=600),
        "arm": ["Placebo"] * 60 + ["Drug"] * 60,
        "sex": ["Women", "Men"] * 60,
    }
)
PEOPLE["died"] = ((rng.random(120) < 0.8) & (PEOPLE["time"] < 600)).astype(int)
WORDS = {"time": "time", "event": {"died": 1}}
ARMS = {"arm": ["Placebo", "Drug"]}


def draw(data=PEOPLE, **more):
    more = {"by": "arm", "levels": ARMS, "time_unit": "days", **WORDS, **more}
    return ts.plot.survival(data, **more)


def outside(own):
    """The curve of Kaplan and Meier as scipy counts it."""
    lost = CensoredData.right_censored(own["time"], own["died"] == 0)
    return ecdf(lost).sf


def curves(ax):
    return [x for x in ax.lines if x.get_drawstyle() == "steps-post"]


def below(page):
    """The rows of numbers below: the numbers, from left to right, by height."""
    renderer = drawn(page)
    (ax,) = page.axes
    floor = ax.xaxis.get_tightbbox(renderer).y0
    rows: dict[int, list] = {}
    for t in ax.texts:
        box = t.get_window_extent(renderer)
        if box.y1 < floor and t.get_text().isdigit():
            rows.setdefault(round(box.y0), []).append((box.x0, int(t.get_text())))
    return [[n for _, n in sorted(rows[y])] for y in sorted(rows, reverse=True)]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_curves_equal_scipy(engine):
    plot = draw(PEOPLE if engine == "pandas" else pl.from_pandas(PEOPLE))
    found = curves(plot.axes)
    assert len(found) == 2
    for line, arm in zip(found, ARMS["arm"], strict=True):
        own = PEOPLE[PEOPLE["arm"] == arm]
        sf = outside(own)
        x, y = line.get_data()
        assert (x[0], y[0]) == (0, 100)
        assert set(own["time"]) <= set(x)
        assert y == pytest.approx(100 * sf.evaluate(x))
    assert found[0].get_linestyle() != found[1].get_linestyle()  # also in grey
    check_readable(plot)


def test_marks_stand_where_somebody_was_last_seen():
    plot = draw()
    marks = [x for x in plot.axes.lines if x.get_marker() == "|" and not x.get_gid()]
    lost = PEOPLE[PEOPLE["died"] == 0]
    for line, arm in zip(marks, ARMS["arm"], strict=True):
        own = lost[lost["arm"] == arm]
        assert sorted(line.get_xdata()) == sorted(own["time"].unique())
        sf = outside(PEOPLE[PEOPLE["arm"] == arm])
        assert line.get_ydata() == pytest.approx(100 * sf.evaluate(line.get_xdata()))
    assert "Censored" in words(plot.pages[0])
    plain = draw(censored=False)
    assert "Censored" not in words(plain.pages[0])
    assert not [x for x in plain.axes.lines if x.get_marker() == "|"]


def test_numbers_at_risk_are_counted_just_before_the_day():
    plot = draw(x_axis={"ticks": "every 100"})
    drawn(plot.pages[0])
    ticks = [t for t in plot.axes.get_xticks() if t <= plot.axes.get_xlim()[1]]
    want = [
        [int(((PEOPLE["arm"] == arm) & (PEOPLE["time"] >= t)).sum()) for t in ticks]
        for arm in ARMS["arm"]
    ]
    assert below(plot.pages[0]) == want
    assert want[0][0] == 60


def test_events_and_censored_below():
    plot = draw(x_axis={"ticks": "every 200"}, numbers_below=["events", "censored"])
    drawn(plot.pages[0])
    ticks = plot.axes.get_xticks()
    want = [
        [
            int(((PEOPLE["arm"] == a) & (PEOPLE["died"] == d)
                 & (PEOPLE["time"] <= t)).sum())
            for t in ticks
        ]
        for d in (1, 0)
        for a in ARMS["arm"]
    ]  # fmt: skip
    assert below(plot.pages[0]) == want
    check_readable(plot)


def test_nothing_below():
    assert below(draw(numbers_below=False).pages[0]) == []


def test_median_line_ends_where_half_are_left():
    plot = draw()
    drops = [x.get_xdata()[0] for x in plot.axes.lines if [*x.get_ydata()] == [50, 0]]
    want = []
    for arm in ARMS["arm"]:
        sf = outside(PEOPLE[PEOPLE["arm"] == arm])
        want.append(sf.quantiles[sf.probabilities <= 0.5][0])
    assert drops == want
    off = draw(medians=False)
    assert not [x for x in off.axes.lines if [*x.get_ydata()] == [50, 0]]


def test_one_minus_is_the_rest():
    up, down = draw(one_minus=True), draw()
    for a, b in zip(curves(up.axes), curves(down.axes), strict=True):
        assert a.get_ydata() == pytest.approx(100 - b.get_ydata())
    assert "With the event (%)" in words(up.pages[0])
    assert any("100% minus" in n for n in up.notes)


def test_bands_are_the_interval_of_the_statistics():
    plot = draw(bands=True)
    own = PEOPLE[PEOPLE["arm"] == "Drug"]
    want = ts.stat.kaplan_meier(own["time"], own["died"])
    band = plot.axes.collections[1]
    corners = band.get_paths()[0].vertices
    k = int(np.flatnonzero(want.events > 0)[4])
    here = corners[corners[:, 0] == want.time[k], 1]
    assert min(abs(here - 100 * want.conf_low[k])) < 1e-9
    assert min(abs(here - 100 * want.conf_high[k])) < 1e-9
    check_readable(plot)


def test_legend_prints_what_the_table_prints():
    plot = draw(compare="Placebo")
    table = ts.survival(
        PEOPLE, by="arm", levels=ARMS, time_unit="days", **WORDS
    ).compare("Placebo").p_values()  # fmt: skip
    found = words(plot.pages[0])
    printed = str(table)
    counts = PEOPLE.groupby("arm")["died"].agg(["sum", "count"])
    for arm in ARMS["arm"]:
        assert f"{counts['sum'][arm]} / {counts['count'][arm]}" in found
    heads = found.index("p-value")
    p = next(w for w in found[heads:] if w.startswith(("0.", "<0.")))
    assert p in printed
    assert "Reference" in found
    ratio = next(w for w in found if w.endswith(")") and w.startswith("0."))
    assert ratio.split(" ")[0] in printed
    assert ratio.split("(")[1].rstrip(")") in printed
    check_readable(plot)


def test_table_and_figure_are_the_same():
    table = ts.survival(PEOPLE, by="arm", levels=ARMS, time_unit="days", **WORDS)
    pd.testing.assert_frame_equal(table.plot().numbers, draw().numbers)
    with pytest.raises(InputError, match="knows its data already"):
        ts.plot.survival(table, by="arm")


def test_panels_and_groups():
    plot = draw(panels="sex", groups=["Drug"])
    assert len(plot.pages[0].axes) == 2
    for ax, sex in zip(plot.pages[0].axes, ["Men", "Women"], strict=True):
        assert ax.get_title(loc="left") + ax.get_title() == sex
        (line,) = curves(ax)
        own = PEOPLE[(PEOPLE["arm"] == "Drug") & (PEOPLE["sex"] == sex)]
        x, y = line.get_data()
        assert y == pytest.approx(100 * outside(own).evaluate(x))
    check_readable(plot)
    with pytest.raises(InputError, match="no group 'Drag'"):
        draw(groups=["Drag"])


def test_shorter_axis_says_what_is_lost():
    plot = draw(x_axis={"max": 200})
    many = int(((PEOPLE["died"] == 1) & (PEOPLE["time"] > 200)).sum())
    assert f"Not shown: {many} events after 200." in plot.notes


def test_other_unit_of_the_axis():
    plot = draw(show_in="months")
    x = curves(plot.axes)[0].get_xdata()
    own = PEOPLE.loc[PEOPLE["arm"] == "Placebo", "time"]
    assert x[-1] == pytest.approx(own.max() / 30.4375)
    assert "Time (months)" in words(plot.pages[0])


def test_little_data():
    check_readable(draw(PEOPLE[PEOPLE["died"] == 1].head(1), levels=None))
    with pytest.warns(SummaryWarning, match="holds nothing"):
        check_readable(draw(PEOPLE.head(0)))
    with pytest.warns(SummaryWarning, match="never holds 1"):
        nobody = draw(PEOPLE.assign(died=0))
    assert all(set(x.get_ydata()) == {100} for x in curves(nobody.axes))
    lost = PEOPLE.astype({"time": float})
    lost.loc[[0, 1, 70], "time"] = np.nan
    plot = draw(lost, x_axis={"ticks": "every 100"})
    assert [row[0] for row in below(plot.pages[0])] == [58, 59]
    assert any("3" in n for n in plot.notes)


@pytest.mark.parametrize("n", [1, 4, 8])
def test_many_groups(n):
    data = PEOPLE.assign(arm=[f"Group number {i % n}" for i in range(120)])
    plot = draw(data, levels=None)
    looks = {(x.get_color(), x.get_linestyle()) for x in curves(plot.axes)}
    assert len(looks) == n
    check_readable(plot)


def test_words_that_are_missing():
    with pytest.raises(InputError, match="name the columns"):
        ts.plot.survival(PEOPLE, time="time")
    with pytest.raises(InputError, match="no times"):
        ts.plot.survival(ts.summary(PEOPLE, ["sex"]))


def test_pilot_study():
    a = pilot("adtte")
    plot = ts.plot.survival(
        a, time="AVAL", event={"CNSR": 0}, by="TRTA", compare="Placebo",
        time_unit="days", x_axis={"ticks": "every 50"},
    )  # fmt: skip
    check_readable(plot)
    names = list(dict.fromkeys(plot.numbers["group"]))
    for line, arm in zip(curves(plot.axes), names, strict=True):
        own = a[a["TRTA"] == arm].rename(columns={"AVAL": "time"})
        own = own.assign(died=(own["CNSR"] == 0).astype(int))
        x, y = line.get_data()
        assert y == pytest.approx(100 * outside(own).evaluate(x))
    ticks = [t for t in plot.axes.get_xticks() if t <= plot.axes.get_xlim()[1]]
    want = [
        [int((a.loc[a["TRTA"] == arm, "AVAL"] >= t).sum()) for t in ticks]
        for arm in names
    ]
    assert below(plot.pages[0]) == want


# ---- what the user can change


def legend(plot):
    """The texts and samples of the legend."""
    (section, *rest) = plot.pages[0].sections
    return section, rest


def key_of_censored(plot):
    """Its part of the plot, from the lower left corner, and the mark. Or nothing."""
    ax = plot.pages[0].axes[0]
    renderer = drawn(plot.pages[0])
    found = [t for t in ax.texts if t.get_text() == "Censored"]
    if not found:
        return None
    (mark,) = [v for v in ax.lines if v.get_gid() == "censored-key"]
    box, sign = found[0].get_window_extent(renderer), mark.get_window_extent()
    assert sign.x1 < box.x0 and box.y0 < (sign.y0 + sign.y1) / 2 < box.y1
    low, high = ax.transAxes.inverted().transform([(sign.x0, box.y0), (box.x1, box.y1)])
    return (*low, *high), mark.get_marker()


def in_the_way(plot, place):
    """Every point of each curve, drawn finely, inside this part of the plot."""
    ax, found = plot.axes, []
    for line in ax.lines:
        way = line.get_transform().transform_path(line.get_path())
        if line.get_drawstyle() == "steps-post":
            x, y = line.get_data()
            x, y = np.repeat(x, 2)[1:], np.repeat(y, 2)[:-1]
            points = np.column_stack([x, y])
        else:
            points = ax.transData.inverted().transform(way.vertices)
        steps = np.linspace(0, 1, 200)[:, None]
        for a, b in pairwise(points):
            spots = a + steps * (b - a)
            at = ax.transAxes.inverted().transform(ax.transData.transform(spots))
            inside = (at > place[:2]) & (at < place[2:])
            found += [*at[inside.all(axis=1)]]
    return found


def test_the_key_of_censored_stands_inside_the_plot_at_its_corner():
    long = PEOPLE.assign(arm=PEOPLE["arm"] + " given twice a day for a year")
    for more in (
        {}, {"compare": "Placebo"}, {"legend": "right"}, {"bands": True},
        {"data": long, "levels": None}, {"numbers_below": False},
    ):  # fmt: skip
        plot = draw(**more)
        place, mark = key_of_censored(plot)
        assert mark == "|"
        assert 0 < place[0] < 0.04 and 0 < place[1] < 0.08  # beside 0, 0
        assert not in_the_way(plot, place)
        assert "Censored" not in str(plot.pages[0].sections)
        check_readable(plot)


def test_a_rising_curve_starts_at_the_corner_so_the_key_stands_above():
    plot = draw(one_minus=True)
    place, _ = key_of_censored(plot)
    assert 0 < place[0] < 0.04 and 0.92 < place[3] < 1
    assert not in_the_way(plot, place)


EARLY = PEOPLE.assign(time=[5, *[10] * 35, *[600] * 24] + [600] * 60)
EARLY["all"] = [0] + [1] * 119  # the first group falls to 40% at once ...
EARLY["half"] = EARLY["all"]
EARLY.loc[36:59, "time"] = 12  # ... and to 0% soon after
EARLY.loc[36:59, "half"] = 0  # or it stays there


@pytest.mark.parametrize(
    ("more", "where"),
    [
        ({"data": EARLY, "medians": False, "event": {"all": 1}}, "a curve that falls"),
        ({"data": EARLY, "event": {"half": 1}}, "the line of the median"),
        ({"x_lines": [30]}, "a line of the user"),
        ({"y_lines": [5]}, "a line of the user"),
        ({"legend": {"position": "bottom left", "inside": True}}, "the legend"),
    ],
)
def test_the_key_stands_in_the_legend_if_the_corner_is_taken(more, where):
    plot = draw(**more)
    assert "Censored" in str(plot.pages[0].sections), where
    check_readable(plot)


def test_no_legend_and_no_marks_have_no_key():
    assert key_of_censored(draw(legend=False)) is None
    assert key_of_censored(draw(censored=False)) is None


def test_the_word_of_the_key_can_change():
    plot = draw(texts={"Censored": "Lost"})
    assert "Lost" in words(plot.pages[0]) and "Censored" not in words(plot.pages[0])


@pytest.mark.parametrize("label", ["Censored", "Lost to follow-up"])
@pytest.mark.parametrize(
    ("where", "point"),
    [
        ("top right", (1, 1)),
        ("right top", (1, 1)),
        ("bottom right", (1, 0)),
        ("center", (0.5, 0.5)),
        ((0.3, 0.9), (0.3, 0.9)),
        ((0, 0), (0, 0)),
    ],
)
def test_the_key_stands_where_the_user_wants(where, point, label):
    plot = draw(censored=where, symbols="plus", texts={"Censored": label})
    ax = plot.axes
    renderer = drawn(plot.pages[0])
    (word,) = [t for t in ax.texts if t.get_text() == label]
    (mark,) = [v for v in ax.lines if v.get_gid() == "censored-key"]
    assert mark.get_marker() == "+"
    box, own = word.get_window_extent(renderer), mark.get_window_extent()
    own = [own.x0, box.y0, box.x1, box.y1]
    all_of = ax.get_window_extent()
    assert all_of.x0 < own[0] and own[2] < all_of.x1
    assert all_of.y0 < own[1] and own[3] < all_of.y1
    # As far from the left as the point says, of the room that is left over
    free = (own[0] - all_of.x0) / (all_of.width - (own[2] - own[0]))
    up = (own[1] - all_of.y0) / (all_of.height - (own[3] - own[1]))
    assert (free, up) == pytest.approx(point, abs=0.06)


def test_a_chosen_place_of_the_key_counts_without_a_legend_and_when_it_rises():
    for more in ({"legend": False}, {"one_minus": True}):
        place, _ = key_of_censored(draw(censored="bottom right", **more))
        assert place[0] > 0.8 and place[1] < 0.1
    plot = draw(censored="legend")
    assert key_of_censored(plot) is None
    assert "Censored" in str(plot.pages[0].sections)
    table = ts.survival(PEOPLE, by="arm", levels=ARMS, time_unit="days", **WORDS)
    place, _ = key_of_censored(table.plot(censored="top right"))
    assert place[0] > 0.8 and place[1] > 0.9


@pytest.mark.parametrize(
    ("more", "text"),
    [
        ({"censored": "top rigth"}, "'top rigth' is not a position.*'top right'"),
        ({"censored": (2, 0)}, "censored=: write a word.*two numbers from 0 to 1"),
        ({"censored": 1.5}, "censored=: write a word"),
        ({"censored": "legend", "legend": False}, "there is no legend"),
        (
            {"censored": "top", "symbols": {"Drug": "plus", "Placebo": "circle"}},
            "different symbols",
        ),
    ],
)
def test_a_wrong_place_of_the_key_is_an_error(more, text):
    with pytest.raises(InputError, match=text):
        draw(**more)


def test_the_numbers_of_the_legend_can_be_chosen():
    whole, _ = legend(draw(compare="Placebo"))
    assert [h.split(" (")[0] for h in whole.heads[1:]] == [
        "Events / N", "Median", "Hazard ratio", "p-value",
    ]  # fmt: skip
    plot = draw(compare="Placebo", legend_numbers=["p", "events"])
    some, _ = legend(plot)
    assert some.heads == ("", "p-value", "Events / N")
    assert some.entries[1].cells == (
        whole.entries[1].cells[3],
        whole.entries[1].cells[0],
    )
    assert not [n for n in plot.notes if n.startswith(("Hazard ratio", "NE"))]
    assert [n for n in plot.notes if n.startswith("p-value")]
    check_readable(plot)


def test_a_legend_with_names_only():
    plot = draw(compare="Placebo", legend_numbers=False)
    names, rest = legend(plot)
    assert not names.heads and not rest
    assert [e.label for e in names.entries] == ["Placebo", "Drug"]
    assert not any(e.cells for e in names.entries)
    assert not [n for n in plot.notes if n.startswith(("Hazard ratio", "p-value"))]
    check_readable(plot)


def test_legend_numbers_that_do_not_exist():
    with pytest.raises(InputError, match=r"'hazard ratio' needs a comparison"):
        draw(legend_numbers=["hazard ratio"])
    with pytest.raises(InputError, match=r"'medain' is not known here.*median"):
        draw(legend_numbers="medain")


@pytest.mark.parametrize("place", ["top", "bottom", "right", False])
def test_the_legend_stands_where_the_user_wants(place):
    plot = draw(compare="Placebo", legend=place)
    assert bool(plot.pages[0].sections) is bool(place)
    check_readable(plot)


def test_a_line_type_and_a_symbol_for_each_group():
    plot = draw(
        line_types={"Placebo": "dotted", "Drug": "solid"},
        symbols={"Placebo": "circle", "Drug": "triangle"},
        colors={"Drug": "#aa0000"},
    )
    placebo, drug = curves(plot.axes)
    assert drug.get_linestyle() == "-" and drug.get_color() == "#aa0000"
    assert placebo.get_linestyle() != "-"
    signs = {x.get_marker() for x in plot.axes.lines} - {"None"}
    assert signs == {"o", "^"}
    first, rest = legend(plot)
    assert [e.look["marker"] for e in first.entries] == ["o", "^"]
    assert not rest  # no line "Censored" with only one of the two symbols
    assert (
        "Symbols on the curves = censored observations." in plot.notes
    )
    check_readable(plot)


def test_one_symbol_for_all_groups():
    plot = draw(symbols="plus")
    first, rest = legend(plot)
    assert "marker" not in first.entries[0].look and not rest
    assert key_of_censored(plot)[1] == "+"


def test_wrong_line_types_and_symbols():
    for more, text in [
        ({"line_types": {"Placbo": "solid"}}, r"line_types=: 'Placbo' .*Placebo"),
        ({"line_types": "doted"}, r"'doted' is not a line type.*dotted"),
        ({"line_types": ["solid"]}, r"line_types=: write one word for all groups"),
        ({"symbols": {"Drug": "circel"}}, r"symbols=: 'circel' is not a symbol"),
        ({"symbols": "arrow"}, r"symbols=: an arrow stands for one event"),
        ({"symbols": "circle", "censored": False}, r"with censored=False"),
    ]:
        with pytest.raises(InputError, match=text):
            draw(**more)


THREE = PEOPLE.assign(arm=["Placebo", "Low", "High"] * 40)
DOSES = {"arm": ["Placebo", "Low", "High"]}


@pytest.mark.parametrize("chosen", [["High"], ["Placebo", "High"], "High"])
def test_the_group_to_compare_with_is_always_drawn(chosen):
    plot = draw(THREE, levels=DOSES, compare="Placebo", groups=chosen)
    first, _ = legend(plot)
    assert [e.label for e in first.entries[:2]] == ["Placebo", "High"]
    assert first.entries[0].cells[2] == "Reference"
    whole, _ = legend(draw(THREE, levels=DOSES, compare="Placebo"))
    assert first.entries[1].cells == whole.entries[2].cells
    table = ts.survival(THREE, by="arm", levels=DOSES, **WORDS).compare("Placebo")
    assert set(table.plot(groups=chosen).numbers["group"]) == {"Placebo", "High"}


def test_the_band_goes_on_to_the_end_of_the_curve():
    """At 0% there are no limits. R draws the last ones until then, and so do we."""
    data = PEOPLE.assign(died=1)
    plot = draw(data, bands=True, by=None, levels=None)
    (band,) = plot.axes.collections
    end = data["time"].max()
    corners = band.get_paths()[0].vertices
    last = plot.numbers.iloc[-2:]
    assert corners[:, 0].max() == end
    assert np.isnan(last["conf_low"].iloc[1]), "the numbers say what is known"
    here = corners[corners[:, 0] == end][:, 1]
    assert [here.min(), here.max()] == pytest.approx(
        [100 * last["conf_low"].iloc[0], 100 * last["conf_high"].iloc[0]]
    )


def test_what_the_p_value_needs():
    table = ts.survival(THREE, by="arm", levels=DOSES, **WORDS)
    for made, needs in [
        (table, r"a comparison: \.compare\(\.\.\.\)\.p_values\(\) or compare="),
        (table.compare("Placebo"), r"\.p_values\(\) after \.compare\(\.\.\.\)\."),
        (table.compare("all pairs").p_values(), "one group to compare with"),
    ]:
        with pytest.raises(InputError, match=f"'p' needs {needs}"):
            made.plot(legend_numbers="p")


def test_words_that_the_table_has_already():
    table = ts.survival(PEOPLE, by="arm", levels=ARMS, **WORDS)
    for more in ({"method": "log"}, {"confidence": 0.9}, {"empty": "no"}):
        (word,) = more
        with pytest.raises(InputError, match=f"Write {word}= in"):
            table.plot(**more)


def test_no_note_about_an_interval_that_is_not_drawn():
    said = "Kaplan-Meier estimates with 95% CI (log-log method)."
    assert said in draw().notes  # the median in the legend has one
    assert said in draw(legend_numbers=False, bands=True).notes
    plain = draw(legend_numbers="events").notes
    assert said not in plain and "Kaplan-Meier estimates." in plain


def test_a_group_with_subjects_of_the_reference_is_no_reference():
    plot = draw(compare="Placebo", total="Everybody", pool={"Any": ["Placebo", "Drug"]})
    (section,) = [s for s in plot._draft.sections if s.heads]
    cells = {e.label: e.cells for e in section.entries}
    ratio = [h.startswith("Hazard ratio") for h in section.heads[1:]].index(True)
    assert cells["Placebo"][ratio] == "Reference"
    assert cells["Everybody"][ratio] == cells["Any"][ratio] == ""
    assert cells["Drug"][ratio] not in ("", "Reference")
    said = "Not compared with Placebo, because of common subjects: Any, Everybody."
    assert said in plot.notes
    assert not any("common subjects" in n for n in draw(compare="Placebo").notes)
    assert said not in draw(compare="Placebo", total="All", legend=False).notes


def test_the_dictionary_of_the_legend_holds_the_headings():
    said = {"events": "Deaths / N", "median": "Median (days)"}
    assert draw(legend_numbers=said)._draft.sections[0].heads[1:] == (*said.values(),)
    with pytest.raises(InputError, match="legend_numbers=: write a text"):
        draw(legend_numbers={"events": 3})
