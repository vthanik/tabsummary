"""Shaded areas in place of the error bars: means, concentration and hazard."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(3)
WEEKS = [0, 2, 4, 8, 12]
VISITS = pd.DataFrame(
    [
        {"id": i, "arm": "Drug" if i % 2 else "Placebo", "week": w,
         "sex": "Female" if i % 3 else "Male",
         "value": 20 + (i % 2) * w / 2 + RNG.normal(0, 4)}
        for i in range(60) for w in WEEKS
    ]
)  # fmt: skip
DEATHS = pd.DataFrame(
    {
        "id": range(200), "arm": ["A", "B"] * 100,
        "days": RNG.exponential([60, 110] * 100).round() + 1,
        "died": RNG.integers(0, 2, 200),
    }
)  # fmt: skip


def means(table=VISITS, **more):
    said = {"x": "week", "by": "arm", "id": "id", **more}
    return ts.plot.means(table, "value", **said)


def drug(table=VISITS, **more):
    said = {"x": "week", "by": "arm", "id": "id", **more}
    return ts.plot.concentration(table, "value", **said)


def hazard(**more):
    said = {"time": "days", "event": {"died": 1}, "by": "arm", "width": 30, **more}
    return ts.plot.hazard(DEATHS, **said)


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def label(plot):
    return " ".join(texts(plot._layout_of(), "axis_labels"))


def notes(plot):
    return " ".join(plot.notes)


@pytest.mark.parametrize("figure", [means, drug, hazard])
def test_an_area_stands_in_place_of_the_error_bars(figure):
    plot = figure().bands()
    assert marks(plot, "bands") and not marks(plot, "intervals")
    assert "Shaded area = " in notes(plot) and "rror bars" not in notes(plot)
    assert not faults(plot._layout_of())


@pytest.mark.parametrize("figure", [means, drug, hazard])
def test_both_are_drawn_if_both_are_asked_for(figure):
    for plot in (figure().bands().intervals(), figure().intervals().bands()):
        assert marks(plot, "bands") and marks(plot, "intervals")
        assert "Shaded area and error bars = " in notes(plot)
    plot = figure().bands().intervals(group=figure()._spec.groups[0])
    assert {m.group for m in marks(plot, "intervals")} == {plot._spec.groups[0]}


def test_the_area_has_the_limits_of_the_error_bars():
    for bar, band in zip(
        marks(means(), "intervals"), marks(means().bands(), "bands"), strict=True
    ):
        assert (bar.group, *bar.x) == (band.group, *band.x)
        assert np.array_equal(bar.y, band.y) and np.array_equal(bar.y2, band.y2)
        assert bar.own["color"] == band.own["color"]
    upper = means(intervals="upper").bands()
    (line, _), (band, _) = marks(upper, "lines"), marks(upper, "bands")
    assert np.array_equal(line.y, band.y) and (band.y2 > band.y).all()
    assert "Shaded area = mean to upper limit of the 95% CI" in notes(upper)


def test_the_groups_stand_at_their_visit_if_nothing_has_an_error_bar():
    assert {m.aside for m in marks(means().bands(), "points")} == {0.0}


def test_one_group_alone_has_an_area():
    plot = means().bands(group="Drug", alpha=0.3)
    assert [m.group for m in marks(plot, "bands")] == ["Drug"]
    assert [m.group for m in marks(plot, "intervals")] == ["Placebo"]
    assert "Shaded area and error bars = " in notes(plot)


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda p: p, "value, mean (95% CI)"),
        (lambda p: p.bands(), "value, mean (95% CI)"),
        (lambda p: p.intervals(visible=False), "value, mean"),
        (lambda p: p.bands().bands(visible=False).intervals(visible=False),
         "value, mean"),
        (lambda p: p.y_axis(label="My own (95% CI)").intervals(visible=False),
         "My own (95% CI)"),
    ],
)  # fmt: skip
def test_the_axis_label_says_what_is_drawn(change, says):
    plot = change(means())
    assert says in texts(plot._layout_of(), "axis_labels")
    assert ("95% CI" in plot.alt) == ("intervals" in {
        m.part for m in plot._layout_of().plots[0].marks
    } or bool(marks(plot, "bands")))  # fmt: skip


def test_the_label_of_a_comparison_and_of_other_figures():
    plot = means(relative_to="Placebo")
    assert "mean difference to Placebo (95% CI)" in label(plot.bands())
    bare = plot.intervals(visible=False)
    assert "mean difference to Placebo" in label(bare) and "CI" not in label(bare)
    assert "Error bars" not in notes(bare)
    quartiles = means(stats="median (q1, q3)").intervals(visible=False)
    assert "value, median" in texts(quartiles._layout_of(), "axis_labels")
    dose = ts.plot.dose_response(
        VISITS.assign(dose=VISITS["id"] % 4), "value", x="dose",
        where={"week": 12}, id="id",
    )  # fmt: skip
    assert "95% CI" in label(dose)
    assert "95% CI" not in label(dose.intervals(visible=False))


def missing(week, group="Drug"):
    """The subjects of a group came to this visit, and have no value."""
    table = VISITS.copy()
    table.loc[(table["week"] == week) & (table["arm"] == group), "value"] = np.nan
    return table


def test_the_area_breaks_where_the_line_breaks():
    plot = means(missing(2)).bands()
    band = next(m for m in marks(plot, "bands") if m.group == "Drug")
    line = next(m for m in marks(plot, "lines") if m.group == "Drug")
    assert np.array_equal(np.isnan(band.y), np.isnan(line.y))
    assert np.isnan(band.y).sum() == 1
    (bar,) = marks(plot, "intervals")  # week 0 stands alone
    assert (bar.group, *bar.x) == ("Drug", 0.0)
    assert "Shaded area and error bars = " in notes(plot)
    assert not marks(plot.intervals(visible=False), "intervals")
    joined = plot.lines(missing="join")
    assert not np.isnan(marks(joined, "bands")[0].y).any()
    assert not marks(joined, "intervals")


def test_a_group_whose_visits_all_stand_alone_has_error_bars_only():
    table = missing(2)
    late = (table["arm"] == "Drug") & (table["week"] > 4)
    table.loc[late, "value"] = np.nan
    plot = means(table).bands().group("Placebo", visible=False)
    assert not marks(plot, "bands") and len(marks(plot, "intervals")) == 1
    assert "Shaded" not in notes(plot)


def test_a_visit_apart_keeps_its_error_bar():
    table = VISITS.assign(visit=VISITS["week"].map(lambda w: f"Week {w}"))
    table.loc[table["week"] == 12, "visit"] = "End"
    plot = means(table, x="visit", apart="End").bands()
    bars = marks(plot, "intervals")
    assert len(bars) == 2 and all(len(m.x) == 1 for m in bars)
    assert all(len(m.x) == 4 for m in marks(plot, "bands"))
    assert not faults(plot._layout_of())


def test_the_hazard_has_an_area_in_steps():
    plot = hazard().bands()
    rows = plot.numbers
    for m in marks(plot, "bands"):
        own = rows[(rows["group"] == m.group) & rows["conf_high"].notna()]
        for row in own.itertuples():
            here = (m.x >= row.start) & (m.x <= row.end) & np.isfinite(m.y2)
            assert (np.isclose(m.y2, row.conf_high) & here).sum() >= 2
            assert (np.isclose(m.y, row.conf_low) & here).sum() >= 2
    high = plot._layout_of().plots[0].y.scale.high
    assert high >= rows["conf_high"].max()


def test_an_area_below_zero_goes_to_the_edge_of_a_log_axis():
    table = VISITS.copy()
    table["value"] = np.exp(RNG.normal(0, 1.6, len(table)))
    plot = drug(table).bands().y_axis(scale="log")
    low = plot._layout_of().plots[0].y.scale.low
    assert low in {float(v) for m in marks(plot, "bands") for v in m.y}
    note = "Shaded area at the edge = its lower limit is 0 or below, which has no place"
    assert note in notes(plot)
    assert note not in notes(drug(table).bands())
    assert "Arrow" not in notes(plot)


@pytest.mark.parametrize(
    ("plot", "says"),
    [
        (lambda: means(stats="mean"), "stats='mean' has no interval"),
        (lambda: drug(stats="median"), "stats='median' has no interval"),
        (lambda: means(x=None, where={"week": 2}), "one mean for each group"),
        (lambda: means(x="sex", where={"week": 2}), "'sex' has no order"),
        (lambda: means(where={"week": 2}), "here is one visit"),
    ],
)
def test_an_area_that_cannot_be_drawn_is_an_error(plot, says):
    with pytest.raises(InputError) as error:
        plot().bands()
    assert str(error.value).startswith("bands(): ") and says in str(error.value)


def test_a_theme_does_not_show_areas_and_does_not_count_as_a_wish():
    look = ts.plot.Theme().bands(alpha=0.4).intervals(linewidth=3)
    assert not marks(means().theme(look), "bands")
    plot = means().theme(look).bands()
    assert marks(plot, "bands") and not marks(plot, "intervals")


def test_panels_studies_and_polars():
    plot = means(pl.from_pandas(VISITS), panels="sex", id="id").bands()
    assert all(marks(plot, "bands", i) for i in range(2))
    people = VISITS.drop_duplicates("id")[["id", "arm"]]
    study = ts.subject_data(people, id="id", by="arm")
    own = study.plot.means(VISITS, "value", x="week").bands()
    assert marks(own, "bands") and not marks(own, "intervals")
