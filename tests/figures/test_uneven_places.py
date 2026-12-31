"""Places such as doses: 0 on a log axis, a group that stands apart, and too many."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from looking import faults, texts

from tabsummary import InputError
from tabsummary.plot._parts import parts_of
from tabsummary.plot._spec import Axis, Below, Mark, Panel, Ref, Spec
from tabsummary.plot.figure import Figure

DOSES = (0.0, 1.0, 3.0, 10.0, 30.0, 100.0)
AXIS = Axis(
    "Dose (mg)", low=0, high=120, ticks=[*DOSES, "Old drug"], thin=True,
    places={**{f"{d:g}": d for d in DOSES}, "Old drug": 120.0},
    on_log={0.0: 0.4, 110.0: 180.0, 120.0: 250.0},
)  # fmt: skip


def figure(axis: Axis = AXIS) -> Figure:
    at = np.array([*DOSES, 120.0])
    own = {"color": "#000000", "marker": "o"}
    marks = (
        Mark("points", "points", at, at / 120, own=own),
        Mark("lines", "line", at[:2], at[:2], own=own, only="linear"),
        Mark("lines", "line", at[1:3], at[1:3], own=own, only="log"),
    )
    parts = {"points": True, "lines": True, "axis_table": True}
    return Figure._of(
        Spec(
            "means", {**parts_of("means"), **parts},
            (Panel("", marks, axis, Axis("Effect")),), ("",),
            refs=(Ref("x", (110.0,), key="reflines-apart", quiet=True),),
            below=Below({"n": "n"}, lambda *a: ["12"] * len(a[3]), ("",), ("n",),
                        "subjects"),
        )
    )  # fmt: skip


def plot_of(it: Figure):
    page = it._layout_of()
    assert faults(page) == []
    return page.plots[0], page


def test_only_places_with_room_have_a_name_and_a_note_tells_the_others():
    plot, page = plot_of(figure())
    assert plot.x.texts == ["0", "10", "30", "100", "Old drug"]
    assert "Number of subjects not shown at 1 and 3." in page.notes
    assert not any("log axis" in n for n in page.notes)


def test_a_narrow_figure_names_fewer_places():
    plot, page = plot_of(figure().layout(width=3.5).font(fontsize=10))
    assert plot.x.texts[0] == "0" and plot.x.texts[-1] == "Old drug"
    assert len(plot.x.texts) < 5
    assert texts(page, "axis_table").count("12") == len(plot.x.texts)


def test_zero_and_the_group_apart_have_their_place_on_a_log_axis():
    plot, page = plot_of(figure().x_axis(scale="log"))
    assert plot.x.texts == ["0", "1", "3", "10", "30", "100", "Old drug"]
    at = plot.x.scale([0, 1, 100, 110, 120])
    np.testing.assert_allclose(at, plot.x.scale([0.4, 1, 100, 180, 250]))
    (drawn,) = [m.x for m in plot.marks if m.part == "points"]
    assert drawn.tolist() == [0.4, 1, 3, 10, 30, 100, 250]
    assert (np.diff(at) > 0.02).all() and at[0] > 0 and at[-1] < 1
    assert "The value 0 is placed at the left end of the log axis." in page.notes


def test_a_mark_for_one_scale_is_left_out_on_the_other():
    for scale, end in (("linear", 0.0), ("log", 1.0)):
        plot, _ = plot_of(figure().x_axis(scale=scale))
        (line,) = [m for m in plot.marks if m.part == "lines"]
        assert line.x[0] == end


def test_own_ticks_and_limits_can_name_the_zero():
    plot, _ = plot_of(figure().x_axis(scale="log", ticks=[0, 10, 100]))
    assert plot.x.texts == ["0", "10", "100"]
    plot, _ = plot_of(figure().x_axis(scale="log", limits=(0, 100)))
    assert plot.x.texts == ["0", "1", "3", "10", "30", "100"]
    assert plot.x.scale(0) == pytest.approx(0)


def test_the_format_also_holds_beside_a_name():
    plot, _ = plot_of(figure().x_axis(format=".1f"))
    assert plot.x.texts == ["0.0", "10.0", "30.0", "100.0", "Old drug"]


def test_without_a_place_for_zero_the_log_axis_is_refused():
    with pytest.raises(InputError, match="no place on a log axis"):
        figure(replace(AXIS, on_log={})).x_axis(scale="log")._layout_of()
