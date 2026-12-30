"""Means over visits: where the symbols and the ends of the bars stand."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, alt, data, from_r
from reading import check_readable, drawn, texts, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import styles

WEEKS = [0, 2, 4, 6, 8, 12, 16, 20, 24, 26]
LEVELS = {"group": ARMS}


def draw(table=None, value="value", **more):
    more = {"time": "week", "by": "group", "id": "id", "levels": LEVELS, **more}
    return ts.plot.means(alt() if table is None else table, value, **more)


def found(plot, number=0, names=ARMS):
    """By group and nearest week, from the artists: middle, low, high."""
    ax = plot.pages[0].axes[number]
    color = {look.line: name for name, look in styles(names).items()}
    middles, bars = {}, {}
    for line in ax.lines:
        name = color.get(line.get_color())
        if line.get_gid() == "bar":
            (x, _), (low, high) = line.get_data()
            bars[name, round(float(x), 6)] = (low, high)
        elif (line.get_gid() or "").startswith("tip-"):
            (x,), (y,) = line.get_data()
            middles[name, round(float(x), 6)] = y
    out = {}
    for (name, x), y in middles.items():
        week = min(WEEKS, key=lambda w: abs(w - x))
        assert (name, week) not in out
        out[name, week] = (y, *bars.get((name, x), (np.nan, np.nan)))
    return out


@pytest.mark.parametrize(
    ("stats", "want"),
    [
        ("mean (ci)", ("mean", "low", "high")),
        ("median (q1, q3)", ("median", "q1", "q3")),
        ("median (min, max)", ("median", "min", "max")),
        ("geometric mean (ci)", ("gmean", "glow", "ghigh")),
    ],
)
def test_symbols_and_bars_are_the_numbers_of_r(stats, want):
    here = found(draw(stats=stats))
    assert len(here) == 30
    for (group, week), three in here.items():
        r = [from_r("visits", group, week, s) for s in want]
        assert three == pytest.approx(r, rel=1e-9)


@pytest.mark.parametrize("spread", ["sd", "se"])
def test_sd_and_se_go_down_and_up(spread):
    for (group, week), three in found(draw(stats=f"mean ({spread})")).items():
        mean, by = (from_r("visits", group, week, s) for s in ("mean", spread))
        assert three == pytest.approx((mean, mean - by, mean + by), rel=1e-9)


def test_difference_to_a_group_is_the_welch_interval():
    plot = draw(value="change", compare="Placebo")
    here = found(plot)
    assert {g for g, _ in here} == {"Low dose", "High dose"}
    assert len(here) == 18
    for (group, week), three in here.items():
        r = [from_r("change to placebo", group, week, s)
             for s in ("difference", "low", "high")]  # fmt: skip
        assert three == pytest.approx(r, rel=1e-8)
    said = " ".join(words(plot.pages[0]))
    assert "mean difference to Placebo (95% CI)" in said.replace("\n", " ")


def test_difference_is_the_one_of_the_table():
    rows = draw(value="change", compare="Placebo").numbers
    week = alt()[lambda d: d.week == 8]
    table = ts.summary(week, "change", by="group", id="id", levels=LEVELS)
    text = str(table.stats("mean").compare("Placebo"))
    for _, row in rows[rows.time == "8"].iterrows():
        assert f"{row.value:.1f} ({row.low:.1f}, {row.high:.1f})" in text


def test_numbers_below_count_the_values_under_each_visit():
    plot = draw()
    page = plot.pages[0]
    drawn(page)
    ax = page.axes[0]
    names = {}
    for t in texts(page):
        if t.get_text() in ARMS:
            box = t.get_window_extent()
            names[t.get_text()] = (box.y0 + box.y1) / 2
    seen = 0
    for t in texts(page):
        box = t.get_window_extent()
        x, y = (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2
        for name, height in names.items():
            if abs(y - height) < 2 and t.get_text().isdigit():
                week = min(
                    WEEKS, key=lambda w: abs(ax.transData.transform((w, 0))[0] - x)
                )
                assert abs(ax.transData.transform((week, 0))[0] - x) < 1.5
                assert int(t.get_text()) == from_r("visits", name, week, "n")
                seen += 1
    assert seen > 20


def test_groups_never_stand_at_the_same_place():
    page = draw().pages[0]
    drawn(page)
    ax = page.axes[0]
    xs = sorted(
        ax.transData.transform((line.get_xdata()[0], 0))[0] * 72 / page.dpi
        for line in ax.lines
        if (line.get_gid() or "").startswith("tip-")
    )
    assert len(xs) == 30
    assert min(np.diff(xs)) > 4  # points


def test_every_group_has_its_own_line_and_symbol():
    page = draw().pages[0]
    lines = [x for x in page.axes[0].lines if len(x.get_xdata()) == len(WEEKS)]
    assert len({str(x.get_linestyle()) + str(x._dash_pattern) for x in lines}) == 3
    symbols = {
        str(x.get_marker())
        for x in page.axes[0].lines
        if (x.get_gid() or "").startswith("tip-")
    }
    assert len(symbols) == 3


def test_named_visits_stand_at_their_week_and_one_apart():
    table = alt().replace({"visit": {"Week 26": "End"}})
    order = ["Baseline", "Week 2", "Week 8", "End"]
    plot = draw(table, time="visit", levels=LEVELS | {"visit": order}, apart="End")
    ax = plot.pages[0].axes[0]
    ticks = dict(
        zip([t.get_text() for t in ax.get_xticklabels()], ax.get_xticks(), strict=True)
    )
    assert [ticks[k] for k in order[:3]] == [0, 2, 8]
    assert ticks["End"] > 8
    lines = [x for x in ax.lines if len(x.get_xdata()) == 3]
    assert len(lines) == 3  # no line leads to the visit that stands apart
    assert not any("other visits" in note for note in plot.notes)


def test_panels_with_far_scales_have_their_own_axis():
    plot = draw(data("labs"), panels="test")
    alt_axis, alb_axis = (ax.get_ylim() for ax in plot.pages[0].axes[:2])
    assert alb_axis[0] > alt_axis[1]
    assert "The scale of the value axis differs between the panels." in plot.notes
    albumin = data("labs")[lambda d: d.test.str.startswith("Alb")]
    want = albumin.groupby(["group", "week"])["value"].mean()
    for (group, week), three in found(plot, 1).items():
        assert three[0] == pytest.approx(want[group, week])


def test_polars_gives_the_same_figure():
    assert found(draw(pl.from_pandas(alt()))) == found(draw())


def test_from_subject_data_with_all_subjects():
    people = ts.subject_data(data("people"), id="id", by="group", levels=LEVELS)
    table = alt()[lambda d: d["id"] != data("people")["id"][0]].drop(columns="group")
    plot = people.plot.means(table, "value", time="week")
    assert "Placebo (N = 86)" in words(plot.pages[0])
    assert any("1 with no row" in n for n in plot.notes)


def test_missing_values_are_counted():
    table = alt().copy()
    gone = table["id"] == table["id"].iloc[0]
    table.loc[gone, "value"] = np.nan
    plot = draw(table)
    assert "1 of 254 subjects is not shown: 1 with no value." in plot.notes[0] or (
        "1 of 254" in plot.notes[0]
    )


def test_a_geometric_mean_of_zero_is_not_drawn_and_the_note_says_why():
    table = pd.DataFrame(
        {
            "id": [1, 2, 3, 4] * 2, "week": [0] * 4 + [2] * 4, "arm": list("AABB") * 2,
            "value": [3.0, 5, 2, 8, 0, -1, 4, 9],
        }
    )  # fmt: skip
    more = {"time": "week", "id": "id", "by": "arm", "stats": "geometric mean (ci)"}
    said = "value: 1 value is 0 and 1 is negative; the logarithm is not defined. "
    note = said + "No geometric mean is shown there."
    for ref, count in ((None, 3), ("B", 1)):
        plot = ts.plot.means(table, "value", compare=ref, **more)
        assert note in plot.notes
        assert len(plot.numbers) == count
    assert any("t interval on the log scale" in n for n in plot.notes)
    for made in (ts.plot.means, ts.plot.lines):
        words_ = {**more, "stats": "geometric mean"}
        with pytest.raises(InputError, match=r"above 0\. value: 1 value is 0"):
            made(table[table["week"] == 2].query("arm == 'A'"), "value", **words_)
        assert note in made(table, "value", **words_).notes
    good = ts.plot.means(table[table["week"] == 0], "value", **more)
    assert not any("logarithm is" in n for n in good.notes)


def test_points_without_error_bars_stand_at_their_visit():
    assert set(draw().numbers["x"]) >= set(WEEKS)
    # Without error bars nothing is hidden, so every point stands at its visit.
    for more in ({"stats": "mean"}, {"offset": False}):
        plot = draw(**more)
        assert set(plot.numbers["x"]) == set(WEEKS)


def test_a_group_never_stands_at_the_time_of_another_day():
    hours = [1, 5, 10, 18, 36]
    table = pd.DataFrame(
        [
            {"id": f"{g}{i}", "arm": g, "hour": h, "value": 40 - h + i}
            for g in "ABCDEF" for i in range(4) for h in hours
        ]
    )  # fmt: skip
    more = {"time": "hour", "id": "id", "by": "arm"}
    for made in (ts.plot.means, ts.plot.concentration):
        rows = made(table, "value", **more).numbers
        away = np.abs(rows["x"] - rows["time"].astype(float))
        assert 0 < away.max() <= 0.15 * 4 + 1e-9  # 4 hours is the smallest distance
        rows = made(table, "value", **more, offset=False).numbers
        assert set(rows["x"]) == set(hours)


def test_marks_at_calculated_times_are_rounded():
    table = pd.DataFrame(
        [
            {"id": i, "log": float(np.log(h + 1)), "value": h + i}
            for i in range(3) for h in (1, 5, 10, 18)
        ]
    )  # fmt: skip
    for made in (ts.plot.means, ts.plot.lines):
        plot = made(table, "value", time="log", id="id")
        ax = plot.pages[0].axes[0]
        assert [t.get_text() for t in ax.get_xticklabels()] == [
            "0.69", "1.79", "2.40", "2.94",
        ]  # fmt: skip
        assert ax.get_xticks() == pytest.approx(sorted(table["log"].unique()))


def test_one_subject_has_no_bar():
    one = pd.DataFrame({"id": [1, 1], "week": [0, 2], "value": [3.0, 5.0]})
    plot = ts.plot.means(one, "value", time="week", id="id")
    note = "2 points have no error bar because of too few distinct values."
    assert note in plot.notes
    assert not [x for x in plot.pages[0].axes[0].lines if x.get_gid() == "bar"]
    check_readable(plot)


def test_a_bar_beyond_the_axis_is_cut_without_its_cap():
    plot = draw(stats="mean (sd)", y_axis={"max": 25})
    high = {k: v[2] for k, v in found(plot).items()}
    assert max(high.values()) == 25
    cut = sum(v == 25 for v in high.values())
    assert f"{cut} error bars truncated at the end of the axis." in plot.notes


@pytest.mark.parametrize("groups", [1, 3, 8])
@pytest.mark.parametrize("more", [{}, {"panels": "arm"}, {"legend": "right"}])
def test_readable_with_long_names(groups, more):
    rng = np.random.default_rng(1)
    rows = [
        (f"{g}-{s}", f"Group with a rather long name number {g + 1}", w,
         f"Follow-up visit after the end of number {w}", 10 + g + rng.normal())
        for g in range(groups) for s in range(6) for w in range(5)
    ]  # fmt: skip
    table = pd.DataFrame(rows, columns=["id", "arm", "week", "visit", "v"])
    if "panels" in more and groups == 8:
        table["arm"] = table["arm"].str[-1]
    plot = ts.plot.means(
        table, "v", time="visit", id="id", by="arm",
        numbers_below=["n", "mean (sd)"], **more,
    )  # fmt: skip
    check_readable(plot)


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"time": None}, "time="),
        ({"stats": "sd"}, "must begin with"),
        ({"stats": "mean (q1)"}, "gives no bar"),
        ({"compare": "Nobody"}, "Nobody"),
        ({"apart": "99"}, "no visit"),
        ({"numbers_below": "percent"}, "does not fit"),
        ({"id": None}, "id="),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_two_values_of_one_subject_are_an_error():
    twice = pd.concat([alt(), alt().iloc[:1]])
    with pytest.raises(InputError, match="has 2 values of value at week 0"):
        draw(twice)


NAMED = pd.DataFrame(
    [{"id": i, "v": f"Week {w}", "value": w + i} for i in range(3) for w in (1, 2, 12)]
)


def test_new_names_of_the_visits_keep_the_distances():
    """The time stands in the names of the data, if the new names do not have it."""
    more = {"time": "v", "id": "id"}
    names = {"First": "Week 1", "Second": "Week 2", "Last": "Week 12"}
    for made in (ts.plot.means, ts.plot.lines):
        plot = made(NAMED, "value", **more, levels={"v": names})
        assert sorted(set(plot.numbers["x"])) == [1, 2, 12]
        ax = plot.pages[0].axes[0]
        assert [t.get_text() for t in ax.get_xticklabels()] == [*names]
        # Joined visits have no single time.
        joined = {"Early": ["Week 1"], "Late": ["Week 12"]}
        plot = made(NAMED, "value", **more, levels={"v": joined})
        assert sorted(set(plot.numbers["x"])) == [1, 12]


@pytest.mark.parametrize("more", [{}, {"apart": "Week 12"}])
def test_a_visit_with_name_and_value_exchanged_is_named(more):
    turned = {"Week 1": "1", "Week 12": "Week 12"}
    said = r"'Week 1' holds '1', which is not in v\..*\{'v': \{'1': 'Week 1'\}\}"
    for made in (ts.plot.means, ts.plot.lines, ts.plot.boxplot):
        with pytest.raises(InputError, match=said):
            made(NAMED, "value", time="v", id="id", levels={"v": turned}, **more)
    # A visit that these data do not have is no error.
    known = {"One": "Week 1", "Later": "Week 52"}
    plot = ts.plot.means(NAMED, "value", time="v", id="id", levels={"v": known})
    assert set(plot.numbers["time"]) == {"One"}


@pytest.mark.parametrize("wrong", ["mean (2 se)", "mean (3 sd)", "mean (1.96 se)"])
def test_a_multiple_of_the_bar_is_refused(wrong):
    with pytest.raises(InputError, match=r'one SE or one SD.*"mean \(ci\)"'):
        draw(stats=wrong)


def test_a_group_with_subjects_of_the_reference_is_noted():
    plot = draw(compare=ARMS[0], total="Everybody")
    said = f"Not compared with {ARMS[0]}, because of common subjects: Everybody."
    assert said in plot.notes
    assert "Everybody" not in set(plot.numbers["group"])
    assert not any("common subjects" in n for n in draw(compare=ARMS[0]).notes)
