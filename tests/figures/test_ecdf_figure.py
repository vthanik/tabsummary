"""Cumulative distribution: each height and each printed number is a count in pandas."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from scipy import stats

import tabsummary as ts
from tabsummary import InputError

DATA = Path(__file__).parents[2] / "validation" / "data"
PEOPLE = pd.read_csv(DATA / "plot_people.csv")
LABS = pd.read_csv(DATA / "plot_labs.csv").query("test.str.startswith('Alanine')")
WEEK = LABS[LABS["week"] == 2]
ARMS = ["Placebo", "Low dose", "High dose"]
STUDY = ts.subject_data(PEOPLE, id="id", by="group", levels={"group": ARMS})
DAYS = pd.DataFrame({"day": pd.date_range("2024-01-01", periods=10, freq="MS")})


def draw(data=WEEK, x="change", **more):
    return STUDY.plot.ecdf(data, x, **more)


def one(values, **more):
    return ts.plot.ecdf(pd.DataFrame({"x": values}), "x", **more)


def lines(plot, panel=0):
    marks = plot._layout_of().plots[panel].marks
    return {m.group: m for m in marks if m.part == "lines"}


def height(m, at):
    """What the eye reads at a place of a line in steps, between two of its values."""
    assert m.steps
    return m.y[np.searchsorted(m.x, at, "right") - 1]


def of(arm, data=WEEK):
    rows = data if arm == "Total" else data[data["group"] == arm]
    return rows["change"].dropna()


# ---- the numbers


@pytest.mark.parametrize("count", ["at or below", "at or above"])
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_every_height_is_a_count(count, engine):
    data = WEEK if engine == "pandas" else pl.from_pandas(WEEK)
    plot = draw(data, count=count, total=True)
    found = lines(plot)
    assert [*found] == [*ARMS, "Total"]
    for arm, m in found.items():
        y = of(arm)
        for at in np.unique(y)[:-1] + 0.05:  # between two values, where it is level
            want = (y <= at) if count == "at or below" else (y >= at)
            assert height(m, at) == pytest.approx(100 * want.mean())
    assert type(plot.numbers) is type(data)


def test_the_curve_is_the_one_of_scipy():
    m = lines(draw())["Placebo"]
    y = of("Placebo")
    here = m.x[(m.x > y.min()) & (m.x < y.max())]
    want = 100 * stats.ecdf(y).cdf.evaluate(here)
    assert [height(m, v) for v in here] == pytest.approx(want)


@pytest.mark.parametrize("count", ["at or below", "at or above"])
def test_a_line_goes_from_edge_to_edge_from_nobody_to_everybody(count):
    plot = draw(count=count)
    side = plot._layout_of().plots[0].x.scale
    for m in lines(plot).values():
        assert (m.x[0], m.x[-1]) == (side.low, side.high)
        assert sorted([m.y[0], m.y[-1]]) == [0, 100]
        assert (np.diff(m.x) >= 0).all()


def test_numbers_and_who_is_missing():
    plot = draw()
    want = of("Placebo").value_counts().sort_index().cumsum()
    have = plot.numbers.query("group == 'Placebo'")
    assert have["value"].to_list() == want.index.to_list()
    assert have["count"].to_list() == want.to_list()
    assert have["percent"].to_list() == pytest.approx(100 * want / want.max())
    n = WEEK["change"].notna().sum()
    start = f"{len(PEOPLE) - n} of {len(PEOPLE)} subjects"
    assert plot.notes[0].startswith(start)


# ---- at=


@pytest.mark.parametrize("count", ["at or below", "at or above"])
def test_at_prints_how_many_reach_a_value(count):
    plot = draw(count=count, at=[5, -5])
    page = plot._layout_of()
    sign = "≤" if count == "at or below" else "≥"
    seen = texts(page, "add_stats")
    assert seen[:3] == ["n", f"{sign} −5", f"{sign} 5"]  # the lower one first
    table = plot.results.set_index(["group", "statistic"])
    want = []
    for arm in ARMS:
        y = of(arm)
        want.append(str(len(y)))
        for at in (-5, 5):
            hit = (y <= at) if count == "at or below" else (y >= at)
            want.append(f"{hit.sum()} ({100 * hit.mean():.1f}%)")
            row = table.loc[(arm, f"{count} {at}")]
            assert row["value"] == pytest.approx(100 * hit.mean())
            assert row["text"] == want[-1]
    assert seen[3:] == want
    strokes = [s for s in page.strokes if s.part == "reflines"]
    assert len(strokes) == 2 and faults(page) == []


def test_at_with_a_name_writes_it_at_the_line():
    page = draw(at={"5 points better": -5})._layout_of()
    assert "5 points better" in texts(page, "reflines")
    assert "≤ −5" in texts(page, "add_stats")


def test_at_counts_in_each_panel():
    data = LABS[LABS["week"].isin([2, 8, 24])]
    plot = draw(data, panels="week", at=0)
    table = plot.results.query("statistic == 'at or below 0'")
    for _, row in table.iterrows():
        own = data[data["week"] == int(row["panel"])]
        y = of(row["group"], own)
        assert row["text"] == f"{(y <= 0).sum()} ({100 * (y <= 0).mean():.1f}%)"
        assert row["text"] in texts(plot._layout_of(), "add_stats")
    assert len(table) == 9 and faults(plot._layout_of()) == []


def test_what_stands_beside_the_names_is_chosen_with_stats():
    plot = draw(at=-5)
    assert texts(plot._layout_of(), "add_stats")[:2] == ["n", "≤ −5"]
    new = plot.add_stats({"at or below -5": "Responders"})
    assert texts(new._layout_of(), "add_stats")[0] == "Responders"
    assert "n" not in texts(new._layout_of(), "add_stats")
    assert texts(plot.add_stats(visible=False)._layout_of(), "add_stats") == []
    blank = plot.add_stats({"at or below -5": ""})
    assert "≤ −5" not in texts(blank._layout_of(), "add_stats")
    comma = draw(at=2.5).formats(decimal_mark=",")._layout_of()
    assert "≤ 2,5" in texts(comma, "add_stats")
    with pytest.raises(InputError, match="at="):
        draw().add_stats("at or below")


def test_a_date_can_be_counted_too():
    plot = ts.plot.ecdf(DAYS, "day", at="2024-03-15")
    assert plot.results.set_index("statistic")["text"]["at or below 2024-03-15"] == (
        "3 (30.0%)"
    )
    assert "≤ 2024-03-15" in texts(plot._layout_of(), "add_stats")
    assert plot.numbers["value"].tolist() == DAYS["day"].tolist()


# ---- names, panels, one group


def test_the_names_stand_at_the_lines_on_request():
    apart = WEEK.assign(change=WEEK["change"] + 60 * WEEK["group"].map(ARMS.index))
    page = draw(apart).legend("lines")._layout_of()
    assert not page.keys and {*ARMS} <= {*texts(page, "legend")}
    assert draw(apart)._layout_of().keys
    assert (
        draw().legend("lines")._layout_of().keys
    )  # three curves on each other: a legend tells them


def test_without_groups_a_note_says_how_many():
    plot = one(np.arange(20.0))
    assert "n = 20." in plot.notes and not texts(plot._layout_of(), "add_stats")
    assert "All" not in texts(plot._layout_of())
    both = one(np.arange(20.0), at=4)
    assert texts(both._layout_of(), "add_stats") == ["≤ 4", "5 (25.0%)"]


def test_panels_say_how_many_in_their_heading_or_beside_the_names():
    data = LABS[LABS["week"].isin([2, 8])]
    plot = ts.plot.ecdf(data, "change", panels="week", id="id")
    sizes = data.dropna(subset="change")["week"].value_counts()
    want = [f"{w} (n = {sizes[w]})" for w in (2, 8)]
    assert texts(plot._layout_of(), "panel_labels") == want
    grouped = draw(data, panels="week")
    n = data.dropna(subset="change").groupby(["week", "group"]).size()
    assert texts(grouped._layout_of(), "add_stats") == [
        "n", *(str(n[w, a]) for w in (2, 8) for a in ARMS)
    ]  # fmt: skip


# ---- the axis


def test_what_lies_beyond_the_limits_is_counted():
    plot = draw().x_axis(limits=(-20, 20))
    y = WEEK["change"].dropna()
    beyond = int(((y < -20) | (y > 20)).sum())
    assert beyond and any(f"{beyond} values" in n for n in plot.notes)
    for arm, m in lines(plot).items():
        assert (m.x[0], m.x[-1]) == (-20, 20)
        assert m.y[0] == pytest.approx(100 * (of(arm) <= -20).mean())


def test_a_log_axis():
    plot = one([1, 2, 5, 10, 100.0]).x_axis(scale="log")
    assert faults(plot._layout_of()) == []
    with pytest.raises(InputError, match="no place on a log axis"):
        one([-1, 2, 5]).x_axis(scale="log")
    cut = one([-1, 2, 5]).x_axis(scale="log", limits=(1, None))
    (m,) = lines(cut).values()
    assert m.x[0] == 1 and m.y[0] == pytest.approx(100 / 3)
    assert any("1 value" in n for n in cut.notes)


def test_a_line_turned_around():
    plot = draw().x_axis(reverse=True)
    assert faults(plot._layout_of()) == [] and len(lines(plot)) == 3


# ---- odd data


@pytest.mark.parametrize("n", [1, 2, 500])
@pytest.mark.parametrize("groups", [1, 8, 20])
def test_odd_numbers_of_subjects(n, groups):
    g = np.random.default_rng(n)
    data = pd.DataFrame({"y": g.lognormal(size=n), "arm": np.arange(n) % groups})
    plot = ts.plot.ecdf(data, "y", by="arm", at={"A": 1})
    for size, wide in ((5, 3.5), (12, 7.2)):
        page = plot.font(fontsize=size).layout(width=wide)._layout_of()
        assert faults(page) == []
    assert len(lines(plot)) == data["arm"].nunique()


def test_an_empty_table_is_a_figure():
    plot = draw(WEEK.head(0))
    assert "No values" in texts(plot._layout_of())
    assert faults(plot._layout_of()) == []


def test_all_values_equal():
    (m,) = lines(one([5, 5, 5])).values()
    assert m.y.tolist() == [0, 100, 100] and m.x[1] == 5


# ---- errors


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"count": "below"}, "at or below"),
        ({"x": "chnge"}, "^x=: there is no variable 'chnge'. Did you mean 'change'"),
        ({"at": "low"}, "at="),
        ({"at": True}, "at="),
        ({"at": {-4: "Responder"}}, r'\{"Responder": -4\}'),
        ({"at": []}, "at="),
    ],
)
def test_errors_say_what_to_write(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_one_value_of_each_subject():
    with pytest.raises(InputError, match=r"Subject 701-1015 has .*where=.*panels="):
        draw(LABS)


def test_very_long_names():
    long = "A combination of two new drugs, given twice daily for 24 weeks"
    data = WEEK.assign(group=WEEK["group"] + ", " + long)
    for more in ({"by": "group"}, {"panels": "group"}):
        plot = ts.plot.ecdf(data, "change", labels={"change": long}, at=0, **more)
        assert faults(plot._layout_of()) == []
        assert faults(plot.layout(width=3.5)._layout_of()) == []
