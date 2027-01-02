"""Box plot: its axes, its legend, and its places."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low Dose", "High Dose"]
rng = np.random.default_rng(6)
LAB = pd.DataFrame(
    [
        {"id": f"{arm} {i}", "arm": arm, "visit": f"Week {w}", "week": w,
         "v": 40.0 + w + round(rng.normal(0, 8), 1)}
        for arm in ARMS for i in range(20) for w in (0, 4, 8, 12)
    ]
)  # fmt: skip
SAID = {"id": "id", "by": "arm", "levels": {"arm": ARMS}}


def draw(data=LAB, **more):
    return ts.plot.boxplot(data, "v", **{"x": "week", **SAID, **more})


def test_limits_keep_the_boxes_at_the_ends_whole():
    plot = draw().x_axis(limits=(0, 8))
    page = plot._layout_of()
    (only,) = page.plots
    low, high = only.x.scale.low, only.x.scale.high
    shown = [
        (a, b) for m in only.marks if m.part == "boxes"
        for a, b in zip(m.x, m.x2, strict=True) if b > low and a < high
    ]  # fmt: skip
    assert len(shown) == 9
    assert all(low <= a and b <= high for a, b in shown)
    assert faults(page) == []


@pytest.mark.parametrize(
    "said", [{"limits": (0, 1)}, {"ticks": [0]}, {"scale": "log"}, {"format": ".1f"}]
)
def test_an_axis_of_names_has_no_limits_and_ticks(said):
    first = LAB[LAB["week"] == 0]
    word = next(iter(said))
    with pytest.raises(InputError, match=rf"{word}=: this axis shows names.*levels="):
        draw(first, x=None).x_axis(**said)
    # Its other words work.
    draw(first, x=None).x_axis(label="Treatment", rotation=45)


def test_one_group_has_a_legend_only_if_the_user_wants_it():
    one = LAB.assign(arm="Blinded")

    def legend(plot):
        return [k.entry.label for k in plot._layout_of().keys]

    plot = draw(one, levels=None)
    assert legend(plot) == []
    assert legend(plot.legend("right")) == ["Blinded"]
    with pytest.warns(ts.SummaryWarning, match="nothing that a legend could explain"):
        assert legend(draw(one, levels=None, by=None).legend("right")) == []


def test_one_named_group_has_its_name_below_its_box():
    first = LAB[LAB["week"] == 0].assign(arm="Blinded")
    named = draw(first, x=None, levels=None)
    assert "Blinded" in texts(named._layout_of(), "tick_labels")
    alone = draw(first, x=None, levels=None, by=None)
    assert "All" not in texts(alone._layout_of())


# ---- dates and names


DAYS = ["2024-01-17", "2024-02-22", "2024-05-31", "2024-12-01"]


def test_dates_stand_at_their_real_distance():
    data = LAB.assign(
        day=pd.to_datetime(LAB["week"].map(dict(zip((0, 4, 8, 12), DAYS, strict=True))))
    )
    plot = draw(data, x="day")
    page = plot._layout_of()
    (only,) = page.plots
    middle = np.unique(np.concatenate(
        [m.about for m in only.marks if m.part == "medians"]))  # fmt: skip
    assert np.diff(middle).tolist() == [36, 99, 184]
    assert any("2024" in t for t in texts(page, "tick_labels"))
    assert [str(d)[:10] for d in plot.numbers["x"].unique()] == DAYS


def test_dates_too_near_for_boxes_stand_at_equal_distances():
    days = pd.to_datetime(
        LAB["week"].map({0: "2024-01-01", 4: "2024-01-02", 8: "2024-01-03",
                         12: "2025-06-01"})
    )  # fmt: skip
    plot = draw(LAB.assign(day=days), x="day")
    assert "The axis of day is not drawn to scale." in plot.notes
    assert "2025-06-01" in texts(plot._layout_of(), "tick_labels")
    with pytest.raises(InputError, match="ticks=: this axis shows names"):
        plot.x_axis(ticks="every month")
    with pytest.raises(InputError, match=r"it holds dates\. Calculate the days first"):
        ts.plot.boxplot(LAB.assign(day=days), "day", by="arm")


def test_the_last_value_keeps_its_own_numbers():
    """It stands second in the data, and last in the figure."""
    later = LAB[LAB["week"] > 0].drop_duplicates("id", keep="last")
    both = pd.concat([LAB[LAB["week"] == 0], later.assign(visit="Last"),
                      LAB[LAB["week"] > 0]])  # fmt: skip
    order = ["Week 0", "Week 4", "Week 8", "Week 12", "Last"]
    plot = draw(both, x="visit", levels={"arm": ARMS, "visit": order})
    names = [t for t in texts(plot._layout_of(), "tick_labels") if t in order]
    assert names == order
    found = plot.numbers.set_index(["group", "x"])["median"]
    for arm in ARMS:
        assert found[arm, "Last"] == later.loc[later["arm"] == arm, "v"].median()
        week = LAB[(LAB["arm"] == arm) & (LAB["visit"] == "Week 4")]
        assert found[arm, "Week 4"] == week["v"].median()


def test_a_name_and_a_value_exchanged_in_levels_are_named():
    with pytest.raises(InputError, match=r"'Week 4' holds 'four', which is not in"):
        draw(x="visit", levels={"visit": {"Week 0": "Week 0", "Week 4": "four"}})


def test_an_empty_label_leaves_the_name_of_the_column_out():
    assert "v" in texts(draw()._layout_of())
    assert "v" not in texts(draw().y_axis(label="")._layout_of())


# ---- the numbers below


TWO = {"arm": {"Placebo": "Placebo", "Drug\n81 mg": "Low Dose", "High": "High Dose"}}


@pytest.mark.parametrize("panels", [None, "sex"])
def test_names_with_two_lines_have_room(panels):
    data = LAB.assign(sex=["F", "M"] * (len(LAB) // 2))
    data["sex"] = data["id"].map(data.drop_duplicates("id").set_index("id")["sex"])
    plot = draw(data, x="visit", levels=TWO, panels=panels).axis_table("n", "mean (sd)")
    page = plot.layout(width=9 if panels else 7.2)._layout_of()
    assert faults(page) == []
    assert "81 mg" in texts(page, "axis_table")


def test_own_headings_of_the_rows():
    plot = draw().axis_table({"n": "Subjects left", "mean (sd)": "Average"})
    said = texts(plot._layout_of(), "axis_table")
    assert {"Subjects left", "Average"} <= {*said}
    assert "Number of subjects" not in said


def test_a_size_without_room_for_the_rows_stops():
    plot = draw().axis_table("n", "mean", "sd", "min", "q1", "median", "q3", "max")
    with pytest.raises(InputError, match=r"layout\(height="):
        plot.layout(height=3)._layout_of()
    assert faults(plot._layout_of()) == []


# ---- the look of the groups


def fills(plot):
    page, looks = plot._layout_of(), plot._looks()
    return {
        m.group: (looks.look("boxes", m.group, own=m.own)["color"],
                  looks.look("boxes", m.group, own=m.own).get("hatch"))
        for m in page.plots[0].marks if m.part == "boxes"
    }  # fmt: skip


def test_a_group_keeps_its_look_when_another_is_left_out():
    every = fills(draw())
    some = fills(draw(where={"arm": ["Placebo", "High Dose"]}, levels=None))
    assert set(some) == {"Placebo", "High Dose"}
    assert fills(draw().group("Low Dose", visible=False)) == {
        k: v for k, v in every.items() if k != "Low Dose"
    }
    study = ts.subject_data(LAB[LAB["week"] == 0], **SAID)
    only = study.plot.boxplot(
        LAB, "v", x="week", where={"arm": ["Placebo", "High Dose"]}
    )
    assert fills(only)["High Dose"] == every["High Dose"]


def test_twenty_groups_have_twenty_looks_and_patterns_can_be_seen():
    from matplotlib.colors import to_hex

    from tabsummary.plot._colors import brightness, hatch_color

    many = LAB.assign(arm=[f"Arm {i % 20:02d}" for i in range(len(LAB))])
    many = many[many["week"] == 0].assign(id=range(len(LAB) // 4))
    many = pd.concat([many.assign(id=many["id"] + 100 * i) for i in range(5)])
    many["arm"] = [f"Arm {i % 20:02d}" for i in range(len(many))]
    found = fills(draw(many, x=None, levels=None))
    assert len(found) == 20 == len({*found.values()})
    hatched = [color for color, hatch in found.values() if hatch]
    assert hatched
    for color in hatched:
        a, b = brightness(to_hex(color)), brightness(to_hex(hatch_color(to_hex(color))))
        assert (max(a, b) + 0.05) / (min(a, b) + 0.05) > 2.5


def test_own_words_for_a_group():
    before, after = draw(), draw().replace_text({"Placebo": "Control"})
    said = texts(after._layout_of())
    assert "Control" in said and "Placebo" not in said
    assert before.numbers.equals(after.numbers)
