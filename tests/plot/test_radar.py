"""Radar plot: how far out each corner is, and the percent that it stands for."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from expected import ARMS, data
from matplotlib.patches import Polygon
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot._colors import styles

SAID = {"id": "id", "by": "group", "out_of": data("people"), "levels": {"group": ARMS}}


def draw(**more):
    return ts.plot.radar(data("effects"), "term", **{"at_least": "8%", **SAID, **more})


def test_percents_are_the_ones_of_bars():
    mine = draw().numbers
    bars = ts.plot.bars(data("effects"), "term", at_least="8%", **SAID).numbers
    both = ["name", "group"]
    for word in ("n", "N", "percent"):
        same = mine.set_index(both)[word].sort_index()
        assert same.tolist() == bars.set_index(both)[word].sort_index().tolist()
    people, events, one = data("people"), data("effects"), mine.iloc[0]
    who = people[people["group"] == one["group"]]["id"]
    own = events[(events["term"] == one["name"]) & events["id"].isin(who)]
    assert (one["n"], one["N"]) == (own["id"].nunique(), len(who))


def test_a_corner_is_as_far_out_as_its_percent():
    plot = draw()
    ax, rows = plot.pages[0].axes[0], plot.numbers
    look = styles(ARMS)
    for arm in ARMS:
        spots = [
            (v.get_xdata()[0], v.get_ydata()[0])
            for v in ax.lines
            if (v.get_gid() or "").startswith("tip-")
            and v.get_color() == look[arm].line
        ]
        own = rows[rows["group"] == arm]["percent"]
        assert [np.hypot(*p) for p in spots] == pytest.approx(own.tolist())
        want = 2 * np.pi * np.arange(len(own)) / len(own)
        for (x, y), turn, far in zip(spots, want, own, strict=True):
            assert (x, y) == pytest.approx((far * np.sin(turn), far * np.cos(turn)))
    assert ax.get_aspect() == 1
    check_readable(plot)


def test_a_rare_event_in_one_panel_keeps_its_percent():
    """``at_least=`` chooses the spokes of the figure, not those of one panel."""
    plot = draw(panels="sex", at_least="15%")
    people, events = data("people"), data("effects")
    rare = 0
    for row in plot.numbers.itertuples():
        who = people[(people["group"] == row.group) & (people["sex"] == row.panel)]
        own = events[events["id"].isin(who["id"]) & (events["term"] == row.name)]
        assert (row.n, row.N) == (own["id"].nunique(), len(who))
        rare += 0 < row.percent < 15
    assert rare
    check_readable(plot)


def test_max_ticks_and_fill():
    plot = draw(y_axis={"max": 60, "ticks": "every 30"}, fill=False)
    assert {"30%", "60%"} <= set(words(plot.pages[0]))
    ax = plot.pages[0].axes[0]
    assert ax.get_xlim() == (-60, 60)
    assert not [p for p in ax.patches if type(p) is Polygon]
    assert [p for p in draw().pages[0].axes[0].patches if type(p) is Polygon]


@pytest.mark.parametrize(
    ("more", "said"),
    [
        ({"at_least": "0.1%"}, "names have no room around the plot"),
        ({"at_least": "50%"}, "at least 3"),
        ({"y_axis": {"max": 5}}, "Write a larger max"),
        ({"y_axis": "log"}, "has no meaning here"),
    ],
)
def test_errors_say_what_to_write(more, said):
    with pytest.raises(InputError, match=said):
        draw(**more)


def test_nobody_at_risk_has_no_corner():
    people = pd.DataFrame({"id": range(8), "sex": ["F"] * 4 + ["M"] * 4})
    events = pd.DataFrame({"id": [0, 1, 4, 5], "term": ["a", "b", "c", "a"]})
    plot = ts.plot.radar(
        events, "term", id="id", by="sex", out_of=people, at_risk={"b": {"sex": "F"}}
    )
    rows = plot.numbers.set_index(["name", "group"])
    assert rows.loc[("b", "M"), "N"] == 0
    assert np.isnan(rows.loc[("b", "M"), "percent"])
    check_readable(plot)


@pytest.mark.parametrize("name", ["radar", "bars"])
def test_help_for_100_percent_of_a_column_works(name):
    draw = getattr(ts.plot, name)
    said = {**SAID, "at_least": "20%", "percent_of": "sex"}
    with pytest.raises(InputError, match="100% is not clear") as error:
        draw(data("effects"), "term", **said)
    assert "within" not in str(error.value) and "columns" not in str(error.value)
    assert "panels='sex'" in str(error.value)
    plot = draw(data("effects"), "term", **said, panels="sex")
    size = data("people").groupby(["sex", "group"]).size()
    for (sex, arm), rows in plot.numbers.groupby(["panel", "group"]):
        assert set(rows["N"]) == {size[sex, arm]}
