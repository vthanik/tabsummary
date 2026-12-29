"""Concentrations: the same points on two axes, and what happens below the limit."""

from __future__ import annotations

import numpy as np
import polars as pl
import pytest
from expected import data, from_r, has_r
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot._colors import styles

DOSES = ["Low dose", "High dose"]
HOURS = sorted(data("drug")["hour"].unique())


def draw(table=None, **more):
    more = {
        "time": "hour", "id": "id", "by": "group", "levels": {"group": DOSES},
        "limit": 0.01, "below": "zero", "below_where": {"text": "<BLQ"}, **more,
    }  # fmt: skip
    table = data("drug") if table is None else table
    return ts.plot.concentration(table, "value", **more)


def found(plot, number):
    """By group and place: middle, low, high."""
    color = {look.line: name for name, look in styles(DOSES).items()}
    middles, bars = {}, {}
    for line in plot.pages[0].axes[number].lines:
        x, y = line.get_data()
        at = color.get(line.get_color()), float(np.round(x[0], 9))
        if line.get_gid() == "bar":
            bars[at] = tuple(y)
        elif (line.get_gid() or "").startswith("tip-"):
            middles[at] = y[0]
    return {at: (y, *bars.get(at, (np.nan, np.nan))) for at, y in middles.items()}


@pytest.mark.parametrize("rule", ["zero", "half", "limit", "leave out"])
def test_means_are_the_ones_of_r_for_each_rule(rule):
    here = found(draw(below=rule), 0)
    for group in DOSES:
        # Each group is a little to the side, so its points go by their order.
        drawn = [here[at] for at in sorted(here) if at[0] == group]
        hours = [f"{h:g}" for h in HOURS]
        hours = [h for h in hours if has_r(f"drug {rule}", group, h, "mean")]
        assert len(drawn) == len(hours) == len(HOURS) - 3 * (rule == "leave out")
        for (mean, low, high), hour in zip(drawn, hours, strict=True):
            r, sd = (from_r(f"drug {rule}", group, hour, s) for s in ("mean", "sd"))
            assert mean == pytest.approx(r, rel=1e-9)
            if sd > 0:
                assert (low, high) == pytest.approx((r - sd, r + sd))


def test_both_axes_show_the_same_but_zero_has_no_place_on_the_log_axis():
    plot = draw()
    left, right = found(plot, 0), found(plot, 1)
    assert [ax.get_yscale() for ax in plot.pages[0].axes] == ["linear", "log"]
    assert {k: v[0] for k, v in left.items() if v[0] > 0} == {
        k: v[0] for k, v in right.items()
    }
    assert len(left) - len(right) == 6
    assert "Not shown: values of 0 or below (log axis)." in plot.notes


def test_limit_is_a_line_on_the_log_axis_only():
    normal, log = draw().pages[0].axes
    flat = [[x.get_ydata()[0] for x in ax.lines if set(x.get_xdata()) == {0, 1}]
            for ax in (normal, log)]  # fmt: skip
    assert 0.01 not in flat[0]
    assert 0.01 in flat[1]
    assert log.get_ylim()[0] < 0.01
    assert "Limit" in [t.get_text() for t in log.texts]


def test_note_counts_the_values_below():
    count = int((data("drug")["text"] == "<BLQ").sum())
    note = (
        f"{count} values below the limit of quantification (0.01): set to half of the "
        "limit."
    )
    assert note in draw(below="half").notes


def test_numbers_below_the_limit_count_too():
    table = data("drug").assign(value=lambda d: d["value"].fillna(0.004))
    assert found(draw(table, below_where=None), 0) == found(draw(), 0)


def test_a_geometric_mean_with_zeros_is_not_drawn():
    plot = draw(stats="geometric mean (ci)", below="zero")
    assert any("No geometric mean is shown there." in n for n in plot.notes)


def test_we_never_choose_the_rule():
    with pytest.raises(InputError, match="Say what they count"):
        draw(below=None)


def test_a_bar_down_to_zero_is_cut_on_the_log_axis():
    table = data("drug").copy()
    late = table["hour"] == 24
    table.loc[late, "value"] = np.where(np.arange(late.sum()) % 9 == 0, 0.5, 0.02)
    plot = draw(table)
    assert (
        "2 error bars truncated: lower limit of 0 or below on a log axis." in plot.notes
    )


def test_one_axis_and_small_figures():
    plot = draw(scale="log", panels="group")
    assert [ax.get_yscale() for ax in plot.pages[0].axes] == ["log", "log"]
    assert set(DOSES) <= set(words(plot.pages[0]))


def test_an_axis_that_ends_at_a_visit_shows_all_groups_there():
    plot = draw(below="half", x_axis={"max": 24})
    low, high = plot.pages[0].axes[0].get_xlim()
    assert len(found(plot, 0)) == 2 * sum(h <= 24 for h in HOURS)
    assert all(low < x < high for _, x in found(plot, 0))


def test_a_point_without_a_bar_is_counted_once_for_both_axes():
    drug = data("drug")
    plot = draw(drug[drug.id == drug.id[0]])
    assert any(n.startswith(f"{len(HOURS)} ") for n in plot.notes)


def test_polars_and_subject_data():
    people = data("drug")[["id", "group"]].drop_duplicates()
    study = ts.subject_data(
        pl.from_pandas(people), id="id", by="group", levels={"group": DOSES}
    )
    plot = study.plot.concentration(
        pl.from_pandas(data("drug").drop(columns="group")), "value", time="hour",
        limit=0.01, below="zero", below_where={"text": "<BLQ"},
    )  # fmt: skip
    assert found(plot, 0) == found(draw(), 0)


@pytest.mark.parametrize("table", ["all", "one", "low", "empty"])
@pytest.mark.parametrize("scale", ["both", "log", "linear"])
@pytest.mark.filterwarnings("ignore:below_where=")
def test_readable(table, scale):
    drug = data("drug")
    rows = {
        "all": drug, "one": drug[drug.id == drug.id[0]], "low": drug[drug.hour == 0],
        "empty": drug.iloc[:0],
    }[table]  # fmt: skip
    check_readable(draw(rows, scale=scale, numbers_below=["n", "mean (sd)"]))


def test_wide_numbers_below_stay_apart():
    below = ["mean (sd)", "median (q1, q3)"]
    for size in (6, 7.2, 10):
        check_readable(draw(numbers_below=below, size=(size, 4.5), limit=None,
                            below="zero"))  # fmt: skip


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"time": None}, "time="),
        ({"limit": 0}, "above 0"),
        ({"below": "nothing"}, "below"),
        ({"limit": None, "below": "half"}, "needs limit="),
        ({"limit": None, "below_where": None}, "needs limit="),
        ({"scale": "sqrt"}, "scale"),
        ({"panels": "group"}, "too small"),
        ({"y_axis": "log"}, "scale="),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)
