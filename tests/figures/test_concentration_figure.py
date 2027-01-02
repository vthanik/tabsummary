"""Drug concentrations: against R, the values below the limit, and the log axis."""

from __future__ import annotations

from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
DOSES = ["Low dose", "High dose"]


@cache
def _drug():
    return pd.read_csv(ROOT / "data" / "plot_drug.csv", keep_default_na=True)


def drug():
    return _drug().copy()


HOURS = sorted(_drug()["hour"].unique())


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def draw(table=None, **more):
    more = {
        "x": "hour", "id": "id", "by": "group", "levels": {"group": DOSES},
        "lloq": 0.01, "below_lloq": "zero", "below_lloq_where": {"text": "<BLQ"},
        **more,
    }  # fmt: skip
    table = drug() if table is None else table
    return ts.plot.concentration(table, "value", **more)


def test_the_level_stands_in_the_word():
    plot = draw(stats="geometric mean (90% ci)", below_lloq="half")
    assert "Error bars = 90% CI for the geometric mean" in " ".join(plot.notes)
    with pytest.raises(InputError, match=r'stats="mean \(90% ci\)"'):
        draw(confidence=0.9)


def page(plot):
    out = plot._layout_of()
    assert faults(out) == []
    return out


def marks(plot, part, panel=0):
    return [m for m in page(plot).plots[panel].marks if m.part == part and len(m.x)]


def found(plot, panel=0):
    """By group and hour, from what is drawn: middle, low, high."""
    out = {}
    for m in marks(plot, "points", panel):
        for x, y in zip(m.x, m.y, strict=True):
            out[m.group, float(x)] = [float(y), np.nan, np.nan]
    for m in marks(plot, "error_bars", panel):
        for x, a, b in zip(m.x, m.y, m.y2, strict=True):
            if (m.group, float(x)) in out:
                out[m.group, float(x)][1:] = [float(a), float(b)]
    return out


def shown(plot, part=""):
    return [t.replace("\n", " ") for t in texts(page(plot), part)]


def notes(plot):
    page(plot)
    return " ".join(plot.notes)


# ---- the numbers


@pytest.mark.parametrize("rule", ["zero", "half", "limit", "exclude"])
def test_means_are_the_ones_of_r_for_each_rule(rule):
    rows = draw(below_lloq=rule).numbers
    here = {(r.group, f"{r.x:g}"): r for r in rows.itertuples()}
    figure = f"drug {'leave out' if rule == 'exclude' else rule}"
    want = {(g, h) for f, g, h, s in r_numbers() if (f, s) == (figure, "mean")}
    assert {*here} == want
    assert len(want) == 2 * (len(HOURS) - 3 * (rule == "exclude"))
    for (group, hour), row in here.items():
        mean, sd = (r_numbers()[figure, group, hour, s] for s in ("mean", "sd"))
        assert row.value == pytest.approx(mean, rel=1e-9)
        assert (row.low, row.high) == pytest.approx((mean - sd, mean + sd), rel=1e-9)


def test_the_picture_shows_these_numbers():
    plot = draw(below_lloq="half")
    rows = plot.numbers
    assert {k: v[0] for k, v in found(plot).items()} == {
        (r.group, r.x): r.value for r in rows.itertuples()
    }


def test_numbers_below_the_limit_count_as_those_with_a_text():
    table = drug().assign(value=lambda d: d["value"].fillna(0.004))
    pd.testing.assert_frame_equal(
        draw(table, below_lloq_where=None).numbers, draw().numbers
    )


def test_a_value_equal_to_the_limit_is_not_below_it():
    table = pd.DataFrame({"id": [1, 2], "hour": [1, 1], "value": [0.5, 0.4]})
    said = {"x": "hour", "id": "id", "lloq": 0.5, "below_lloq": "zero"}
    plot = ts.plot.concentration(table, "value", **said)
    assert plot.numbers["value"].tolist() == [0.25]
    assert "1 value below the limit of quantification (0.5): set to 0." in plot.notes


@pytest.mark.parametrize(
    ("rule", "says"),
    [
        ("zero", "set to 0"),
        ("half", "set to half of the limit"),
        ("limit", "set to the limit"),
        ("exclude", "excluded"),
    ],
)
def test_a_note_counts_the_values_below(rule, says):
    count = int((drug()["text"] == "<BLQ").sum())
    note = f"{count} values below the limit of quantification (0.01): {says}."
    assert note in draw(below_lloq=rule).notes


def test_only_the_rows_that_are_drawn_are_counted():
    one = drug()
    one = one[one["group"] == DOSES[0]]
    count = int((one["text"] == "<BLQ").sum())
    plot = draw(levels={"group": DOSES[:1]})
    assert f"{count} values below the limit" in notes(plot)


def test_the_statistics_use_the_same_values():
    rows = draw(below_lloq="half").results
    table = drug()
    table["value"] = table["value"].fillna(0.005)
    want = table[table["hour"] == HOURS[-1]].groupby("group")["value"]
    want = want.agg(["mean", "std"])
    last = rows[(rows["x"] == HOURS[-1])].set_index(["group", "statistic"])["value"]
    for group in DOSES:
        assert last[group, "mean"] == pytest.approx(want["mean"][group])
        assert last[group, "sd"] == pytest.approx(want["std"][group])


def test_a_geometric_mean_with_zeros_is_not_drawn():
    plot = draw(stats="geometric mean (ci)", below_lloq="zero")
    assert "No geometric mean is shown there." in notes(plot)
    assert (plot.numbers["value"] > 0).all()


# ---- the axes


def sides(plot, panel=0):
    return page(plot).plots[panel].y


def test_the_axis_is_linear_and_holds_zero():
    side = sides(draw())
    assert not side.scale.log
    assert side.scale.low <= 0 <= side.scale.high
    assert 0 in side.places


def test_an_interval_below_zero_does_not_stretch_the_axis():
    # A mean of 1 and an SD of 2: no concentration lies below 0.
    table = pd.DataFrame({"id": range(8), "hour": [1, 2] * 4,
                          "value": [9, 0.1, 8, 0.1, 9, 0.1, 9, 4.1]})  # fmt: skip
    plot = ts.plot.concentration(table, "value", x="hour", id="id")
    low = plot.numbers["low"].min()
    assert low < -0.5
    assert sides(plot).scale.low > low
    assert "Arrow = the interval goes on beyond the axis." in plot.notes


def test_on_a_log_axis_a_mean_of_zero_is_an_arrow_at_the_edge():
    plot = draw()
    log = draw().y_axis(scale="log")
    normal, other = found(plot), found(log)
    assert sides(log).scale.log
    zero = {k for k, v in normal.items() if v[0] == 0}
    assert len(zero) == 6
    assert {k: v[0] for k, v in normal.items() if k not in zero} == {
        k: v[0] for k, v in other.items()
    }
    assert (
        "Arrow at the edge = a value of 0 or below, which has no place on a log "
        "axis (6)." in notes(log)
    )
    here = page(log)
    edge = here.plots[0].bottom
    heads = [m for m in here.marks if m.caps and min(m.y) == pytest.approx(edge)]
    assert len(heads) >= 6
    assert "log axis" not in notes(plot)


def test_the_line_stops_at_a_zero():
    # One value below in the middle: no line leads from 5 to 4 as if it were not there.
    table = pd.DataFrame({"hour": [1, 2, 3, 4, 5], "value": [5, 6, 0, 4, 3.0]})
    plot = ts.plot.concentration(table, "value", x="hour").y_axis(scale="log")
    (line,) = marks(plot, "lines")
    assert np.isnan(line.y).tolist() == [False, False, True, False, False]
    assert "Arrow at the edge" in notes(plot)
    assert "interrupted" not in notes(plot)


def test_the_symbols_choose_the_color_of_the_arrows():
    table = pd.DataFrame({"hour": [1, 2, 3], "value": [5, 0, 4.0]})
    plot = ts.plot.concentration(table, "value", x="hour").y_axis(scale="log")
    (head,) = page(plot.points(color="red")).marks
    assert head.own["color"] == "red"
    assert not page(plot.points(visible=False)).marks


def test_the_limit_is_a_line_on_the_log_axis_only():
    def at(plot):
        here = page(plot)
        p = here.plots[0]
        want = p.bottom + float(p.y.scale(0.01)) * p.high
        return [s for s in here.strokes
                if s.part == "reflines" and s.y == pytest.approx(want)]  # fmt: skip

    plot = draw()
    log = plot.y_axis(scale="log")
    assert not at(plot)
    assert "Limit" not in shown(plot)
    assert len(at(log)) == 1
    assert "Limit" in shown(log, "reflines")
    assert sides(log).scale.low < 0.01
    assert "LLOQ" in shown(log.replace_text({"Limit": "LLOQ"}), "reflines")
    assert not at(log.reflines(visible=False))


def test_a_high_limit_does_not_stretch_the_linear_axis():
    table = pd.DataFrame({"hour": [1, 2, 3], "value": [5.0, 6, 4]})
    said = {"x": "hour", "lloq": 100, "below_lloq": "exclude"}
    plot = ts.plot.concentration(
        pd.concat([table, table.assign(value=[101.0, 104, 102])]), "value", **said
    )
    assert sides(plot).scale.high < 110


def test_a_bar_down_to_zero_has_an_arrow_on_the_log_axis():
    table = drug()
    late = table["hour"] == 24
    table.loc[late, "value"] = np.where(np.arange(late.sum()) % 9 == 0, 0.5, 0.02)
    plot = draw(table).y_axis(scale="log")
    rows = plot.numbers
    assert (rows.loc[rows["x"] == 24, "low"] < 0).all()
    assert "Arrow = the interval goes on beyond the axis." in plot.notes
    # Nor does a bar that ends near 0 make the axis endless.
    assert sides(plot).scale.low > 0.001


def test_a_bar_that_ends_near_zero_does_not_make_the_log_axis_endless():
    table = pd.DataFrame({"id": range(8), "hour": [1] * 4 + [2] * 4,
                          "value": [9, 8, 9, 8, 0.1, 2, 2, 3.06]})  # fmt: skip
    plot = ts.plot.concentration(table, "value", x="hour", id="id")
    rows = plot.numbers
    assert 0 < rows["low"].min() < 0.6
    log = plot.y_axis(scale="log")
    assert sides(log).scale.low > 0.45 * rows["value"].min()


def test_all_values_zero():
    table = pd.DataFrame({"hour": [1, 2], "value": [0.0, 0]})
    plot = ts.plot.concentration(table, "value", x="hour")
    assert len(marks(plot, "points")[0].x) == 2
    log = plot.y_axis(scale="log")
    assert "(2)" in notes(log)


def test_panels_have_the_same_axis():
    plot = draw(panels="group").y_axis(scale="log")
    here = page(plot)
    assert [p.y.scale.log for p in here.plots] == [True, True]
    assert here.plots[0].y.scale.low == here.plots[1].y.scale.low
    assert {*DOSES} <= {*shown(plot, "panel_labels")}


def test_an_axis_that_ends_at_a_time_shows_all_groups_there():
    plot = draw(below_lloq="half").x_axis(limits=(None, 24))
    seen = [k for k in found(plot) if plot._layout_of().plots[0].holds(k[1], 1)]
    assert len(seen) == 2 * sum(h <= 24 for h in HOURS)


def test_the_label_names_the_statistic():
    assert "mean (SD)" in " ".join(shown(draw(), "axis_labels"))


def test_intervals_upward_only():
    for m in marks(draw(below_lloq="half", error_bars="upper"), "error_bars"):
        assert (m.y <= m.y2).all()
        middle = [
            v[0] for k, v in found(draw(below_lloq="half")).items() if k[0] == m.group
        ]
        assert {*np.round(m.y, 9)} <= {*np.round(middle, 9)}


def test_a_point_without_a_bar_is_counted():
    table = drug()
    plot = draw(table[table["id"] == table["id"][0]])
    assert f"{len(HOURS)} points have no error bar" in notes(plot)


# ---- all kinds of data


def test_polars_and_subject_data():
    people = drug()[["id", "group"]].drop_duplicates()
    study = ts.subject_data(
        pl.from_pandas(people), id="id", by="group", levels={"group": DOSES}
    )
    plot = study.plot.concentration(
        pl.from_pandas(drug().drop(columns="group")), "value", x="hour",
        lloq=0.01, below_lloq="zero", below_lloq_where={"text": "<BLQ"},
    )  # fmt: skip
    assert isinstance(plot.numbers, pl.DataFrame)
    assert found(plot) == found(draw())


@pytest.mark.parametrize("table", ["all", "one", "low", "empty"])
@pytest.mark.parametrize("scale", ["log", "linear"])
@pytest.mark.parametrize("width", [3.5, 6.5])
@pytest.mark.filterwarnings("ignore:below_lloq_where=")
def test_every_text_has_its_place(table, scale, width):
    all_ = drug()
    rows = {
        "all": all_, "one": all_[all_.id == all_.id[0]], "low": all_[all_.hour == 0],
        "empty": all_.iloc[:0],
    }[table]  # fmt: skip
    plot = draw(rows).y_axis(scale=scale).layout(width=width)
    if width > 6 and table != "empty":
        few = [0, 12, 24, 36, 48] if table != "low" else [0]
        plot = plot.x_axis(ticks=few).axis_table("n", "mean (sd)")
    page(plot)
    if table == "empty":
        assert "No values" in shown(plot)
    assert plot._repr_png_()


def test_without_values_below_nothing_is_said():
    table = pd.DataFrame({"hour": [1, 2], "value": [5.0, 6]})
    plot = ts.plot.concentration(table, "value", x="hour", lloq=0.1)
    assert "quantification" not in notes(plot)


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"x": None}, "name the variable with the time after the dose, x="),
        ({"x": "hours"}, "hour"),
        ({"lloq": 0}, "above 0"),
        ({"lloq": "0.1"}, "above 0"),
        ({"lloq": True}, "above 0"),
        ({"below_lloq": "nothing"}, "below_lloq="),
        ({"below_lloq": None}, "Say what"),
        ({"lloq": None, "below_lloq": "half"}, "needs lloq="),
        ({"lloq": None, "below_lloq_where": None}, "needs lloq="),
        ({"below_lloq_where": {"txt": "<BLQ"}}, "text"),
        ({"stats": "mean (range)"}, "stats="),
        ({"error_bars": "up"}, "'upper'"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


@pytest.mark.parametrize(
    "stats", ["median (q1, q3)", "geometric mean (ci)", "mean (sd)"]
)
def test_a_name_at_a_line_does_not_touch_the_end_of_an_error_bar(stats) -> None:
    doses = pd.read_csv(ROOT.parent / "docs/examples/data/twodoses.csv")
    plot = ts.plot.concentration(
        doses, "LEVEL", x="HOUR", id="SUBJECT", by="FORM", stats=stats,
        where={"HOUR": ">0, <=12"},
    )  # fmt: skip
    laid = page(plot)
    names = [t for t in laid.texts if t.part == "legend"]
    assert len(names) == 2
    for area in laid.plots:
        for m in area.marks:
            if m.part != "error_bars":
                continue
            assert m.caps
            for ends in ((m.x, m.y), (m.x2, m.y2)):
                x, y = area.at(*ends)
                for name in names:
                    (a, b), (c, d) = name.corners.min(0), name.corners.max(0)
                    beside = (x + m.aside + m.caps / 2 < a) | (
                        x + m.aside - m.caps / 2 > c
                    )
                    assert (beside | (y < b) | (y > d)).all(), (name.text, stats)
