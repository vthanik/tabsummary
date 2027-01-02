"""Dose response: each mean, percent and point of the curve as in R, each n counted."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"
R = {
    (r["test"], r["element"]): float(r["value"])
    for r in csv.DictReader(
        (ROOT / "expected" / "plot_points.csv").read_text().splitlines()
    )
}
CURVE = pd.read_csv(ROOT / "data" / "models_curve.csv")
CURVE["id"] = range(len(CURVE))
DOSES = sorted(CURVE["dose"].unique())
THREE = ("value", "low", "high")
NAMES = [f"{d:g}" for d in DOSES]
figure = ts.plot.dose_response


def want(what: str) -> list[float]:
    return [R[f"dose_response {what}", k] for k in THREE]


def trial(n: int = 300) -> pd.DataFrame:
    """Made-up subjects of two groups at five doses, and an active drug."""
    rng = np.random.default_rng(4)
    out = pd.DataFrame({"id": range(n), "dose": rng.choice([0, 1, 2.5, 5, 10], n)})
    out["sex"] = rng.choice(["Women", "Men"], n)
    out["y"] = 2 + 8 * out["dose"] / (2 + out["dose"]) + rng.normal(0, 3, n)
    out["arm"] = np.where(np.arange(n) % 6 == 0, "Active drug", "New drug")
    out.loc[out["arm"] == "Active drug", "dose"] = np.nan
    return out


def made(n: int, groups: int = 2) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    out = pd.DataFrame({"id": range(n), "y": rng.normal(20, 5, n).round(1)})
    out["arm"] = [f"Group {i % groups + 1}" for i in range(n)]
    out["dose"] = np.resize(np.repeat([0, 1, 3, 10], groups), n)
    return out


def drawn(plot, part, panel=0, group=None):
    return [
        m for m in plot._layout_of().plots[panel].marks
        if m.part == part and group in (None, m.group)
    ]  # fmt: skip


def points(plot, panel=0, group=None) -> np.ndarray:
    found = drawn(plot, "points", panel, group)
    xy = [(x, y) for m in found for x, y in zip(m.x, m.y, strict=True)]
    return np.array(sorted(xy)).reshape(-1, 2)


def value(plot, statistic, group="All", panel=""):
    rows = plot.results
    here = (rows["statistic"] == statistic) & (rows["group"] == group)
    return rows[here & (rows["panel"] == panel)]["value"].item()


def note(plot) -> str:
    return " ".join(plot.notes)


# ---- the numbers


def test_means_and_intervals_as_r():
    plot = figure(CURVE, "resp", x="dose", id="id")
    means = [want(f"mean {d}") for d in DOSES]
    np.testing.assert_allclose(points(plot), np.c_[DOSES, [m[0] for m in means]])
    (bars,) = drawn(plot, "error_bars")
    np.testing.assert_allclose(np.c_[bars.y, bars.y2], [m[1:] for m in means])
    np.testing.assert_allclose(plot.numbers[list(THREE)], means)
    assert plot.numbers["n"].tolist() == [12] * len(DOSES)
    assert "Error bars = 95% CI (t interval)." in note(plot)
    assert plot._layout_of().plots[0].y.axis.label == "resp, mean (95% CI)"
    assert faults(plot._layout_of()) == []


def test_percents_and_intervals_as_r():
    data = CURVE.assign(yes=np.where(CURVE["resp"] > 5, "Y", "N"))
    plot = figure(data, x="dose", event={"yes": "Y"}, id="id")
    percents = [want(f"percent {d}") for d in DOSES]
    np.testing.assert_allclose(plot.numbers[list(THREE)], percents, atol=1e-9)
    np.testing.assert_allclose(points(plot)[:, 1], [p[0] for p in percents])
    assert "Error bars = 95% CI (Wilson)." in note(plot)
    assert plot._layout_of().plots[0].y.scale.low <= 0
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize("log", [False, True])
def test_the_curve_is_the_model_of_r(log):
    plot = figure(CURVE, "resp", x="dose", fit="emax", id="id")
    plot = plot.x_axis(scale="log") if log else plot
    (line,), (band,) = drawn(plot, "fit_lines"), drawn(plot, "bands")
    for d in (30, 100, 200) if log else (0, 30, 100, 200):
        have = [np.interp(d, m.x, y) for m, y in
                ((line, line.y), (band, band.y), (band, band.y2))]  # fmt: skip
        np.testing.assert_allclose(have, want(f"curve {d}"), atol=0.01)
    assert (line.x[0], line.x[-1]) == pytest.approx((5 if log else 0, 200))
    three = [value(plot, f"ed50{end}") for end in ("", " ci low", " ci high")]
    np.testing.assert_allclose(three, want("ed50"), rtol=1e-4)
    shown = "{:.1f} ({:.1f}, {:.1f})".format(*want("ed50"))
    assert shown in " ".join(texts(plot._layout_of(), "add_stats"))
    assert "Curve = Emax model." in note(plot)
    assert "Band = 95% CI of the curve." in note(plot)
    assert "ED50 = dose with 50% of the maximum effect." in note(plot)
    assert faults(plot._layout_of()) == []


def test_all_estimates_of_the_model_can_be_printed():
    plot = figure(CURVE, "resp", x="dose", fit="sigmoid emax", id="id")
    fit = ts.stat.emax(CURVE["resp"], CURVE["dose"], hill=True)
    found = {r.columns[0].lower(): r.estimate for r in fit.estimates}
    for name in ("e0", "emax", "ed50", "hill"):
        assert value(plot, name) == pytest.approx(found[name])
    assert "Hill (95% CI)" not in " ".join(texts(plot._layout_of(), "add_stats"))
    page = plot.add_stats("e0", "emax", "ed50", "hill")._layout_of()
    said = " ".join(texts(page, "add_stats"))
    assert "E0 (95% CI)" in said and "Hill (95% CI)" in said
    assert "E0 = effect at dose 0" in " ".join(page.notes)
    assert faults(page) == []


def test_the_numbers_are_in_the_library_of_the_data():
    names = ["panel", "group", "x", "n", "statistic", *THREE]
    plot = figure(pl.from_pandas(made(40)), "y", x="dose")
    assert isinstance(plot.numbers, pl.DataFrame)
    assert plot.numbers.columns == names
    plot = figure(trial(), "y", x="dose", apart={"arm": "Active drug"})
    assert [*plot.numbers.columns] == [*names[:3], "apart", *names[3:]]


# ---- the doses


def test_doses_stand_to_scale():
    teeth = made(40).assign(dose=lambda d: d["dose"].map({0: 0.5, 1: 1, 3: 2, 10: 4}))
    x = figure(teeth, "y", x="dose")._layout_of().plots[0].x
    assert x.texts == ["0.5", "1", "2", "4"]
    np.testing.assert_allclose(np.diff(x.scale([0.5, 1, 2, 4])) @ [2, 1, -1], 0)
    log = figure(teeth, "y", x="dose").x_axis(scale="log")
    assert log._layout_of().plots[0].x.scale.low > 0.3
    assert "placed" not in note(log)


def test_dose_0_has_a_place_on_a_log_axis():
    plot = figure(CURVE, "resp", x="dose", id="id").x_axis(scale="log")
    page = plot._layout_of()
    x = page.plots[0].x
    assert x.texts == NAMES
    at = x.scale(DOSES)
    assert at[0] > 0 and at[1] - at[0] > 0.05
    np.testing.assert_allclose(np.diff(at[1:]) / np.diff(np.log(DOSES[1:])),
                               (at[2] - at[1]) / np.log(2))  # fmt: skip
    assert "The value 0 is placed at the left end of the log axis." in page.notes
    assert plot.numbers["x"].iloc[0] == 0
    assert faults(page) == []


def test_dose_0_is_written_as_a_number_among_powers():
    plot = figure(CURVE, "resp", x="dose", id="id").x_axis(scale="log", format="power")
    assert plot._layout_of().plots[0].x.texts[0] == "0"


def test_a_log_axis_needs_a_dose_above_zero():
    data = made(20).assign(dose=0)
    with pytest.raises(InputError, match="needs a dose above 0"):
        figure(data, "y", x="dose").x_axis(scale="log")._layout_of()


def test_treatments_that_are_doses_make_one_line():
    data = CURVE.assign(arm="Dose " + CURVE["dose"].astype(str))
    people = ts.subject_data(data, id="id", by="arm")
    plot = people.plot.dose_response("resp", x="dose")
    np.testing.assert_allclose(points(plot)[:, 0], DOSES)
    assert len(drawn(plot, "lines")) == 1
    assert {*plot.numbers["n"]} == {12} and {*plot.numbers["group"]} == {"All"}


def test_groups_and_a_drug_apart():
    data = trial()
    plot = figure(
        data, "y", x="dose", by="sex", fit="emax", apart={"arm": "Active drug"}, id="id"
    )  # fmt: skip
    page = plot._layout_of()
    new = data[data["arm"] == "New drug"]
    for sex in ("Men", "Women"):
        have = points(plot, group=sex)
        means = new[new["sex"] == sex].groupby("dose")["y"].mean()
        np.testing.assert_allclose(have[:5, 0], means.index)
        np.testing.assert_allclose(have[:5, 1], means)
        other = data[(data["sex"] == sex) & (data["arm"] == "Active drug")]
        assert have[5, 0] > 10 and have[5, 1] == pytest.approx(other["y"].mean())
        one = new[new["sex"] == sex]
        half = next(r for r in ts.stat.emax(one["y"], one["dose"]).estimates
                    if r.columns == ("ED50",))  # fmt: skip
        assert value(plot, "ed50", sex) == pytest.approx(half.estimate)
        text = f"{half.estimate:.2f} ({half.conf_low:.2f}, {half.conf_high:.2f})"
        assert text.replace("-", "\N{MINUS SIGN}") in texts(page)
        (line,) = drawn(plot, "fit_lines", group=sex)
        assert line.x.max() == 10
    counts = data.groupby(["sex", data["dose"].fillna(99)]).size()
    table = texts(page, "axis_table")
    for sex in ("Men", "Women"):
        i = table.index(sex)
        assert table[i + 1 : i + 7] == [str(v) for v in counts[sex]]
    assert page.plots[0].x.texts[-2:] == ["10", "Active\ndrug"]
    asides = {m.aside for m in drawn(plot, "error_bars")}
    assert len(asides) == 2 and sum(asides) == pytest.approx(0)
    apart = plot.numbers[plot.numbers["apart"] == "Active drug"]
    assert len(apart) == 2 and apart["x"].isna().all()
    assert faults(page) == []


@pytest.mark.parametrize("scale", ["linear", "log"])
@pytest.mark.parametrize("name", ["Old", "Active control", LONG])
def test_the_group_apart_has_room_for_its_name(scale, name):
    data = trial().replace({"arm": {"Active drug": name}})
    for width in ("89mm", 5, 7.2):
        plot = figure(data, "y", x="dose", apart={"arm": name})
        page = plot.x_axis(scale=scale).layout(width=width)._layout_of()
        *_, highest, last = page.plots[0].x.texts
        assert (highest, " ".join(last.split())) == ("10", name)
        assert faults(page) == []


# ---- what is shown


def test_the_line_joins_the_means_only_without_a_curve():
    plot = figure(CURVE, "resp", x="dose")
    assert len(drawn(plot, "lines")) == 1 and not drawn(plot, "fit_lines")
    plot = figure(CURVE, "resp", x="dose", fit="emax")
    assert not drawn(plot, "lines") and len(drawn(plot, "fit_lines")) == 1
    assert len(drawn(plot.lines(), "lines")) == 1
    with pytest.raises(InputError, match='fit="emax"'):
        figure(CURVE, "resp", x="dose").fit_lines()
    with pytest.raises(InputError, match='fit="emax"'):
        figure(CURVE, "resp", x="dose").add_stats("ed50")
    with pytest.raises(InputError, match="sigmoid emax"):
        figure(CURVE, "resp", x="dose", fit="emax").add_stats("hill")


def test_a_hidden_band_leaves_the_note_and_the_axis():
    plot = figure(CURVE, "resp", x="dose", fit="emax").bands(visible=False)
    assert "Band" not in note(plot) and "Curve = Emax model." in note(plot)


def test_single_subjects_can_be_added():
    plot = figure(CURVE, "resp", x="dose", id="id")
    plot = plot.add_points(CURVE, y="resp", color="gray", alpha=0.5, label="Subject")
    many = [m for m in drawn(plot, "points") if len(m.x) == len(CURVE)]
    np.testing.assert_allclose(np.c_[many[0].x, many[0].y], CURVE[["dose", "resp"]])
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize("by", [None, "sex"])
def test_added_subjects_stand_beside_the_interval(by):
    plot = figure(trial(), "y", x="dose", by=by).add_points(y="y")
    for bar in drawn(plot, "error_bars"):
        group = bar.group if by else ""
        cloud = next(m for m in drawn(plot, "points", group=group) if m.key)
        assert bar.aside - cloud.aside > 2


def test_panels():
    data = trial().query("arm == 'New drug'")
    plot = figure(data, "y", x="dose", panels="sex", fit="emax", id="id")
    page = plot._layout_of()
    assert len(page.plots) == 2
    for i, sex in enumerate(("Men", "Women")):
        rows = data[data["sex"] == sex].groupby("dose")["y"]
        np.testing.assert_allclose(points(plot, i)[:, 1], rows.mean())
        have = plot.numbers.query("panel == @sex")["n"]
        assert have.tolist() == rows.size().tolist()
        assert np.isfinite(value(plot, "ed50", panel=sex))
        assert all(str(n) in texts(page, "axis_table") for n in have)
    assert faults(page) == []


def test_only_the_number_of_subjects_stands_below():
    plot = figure(trial(), "y", x="dose")
    for wrong in ("mean", "ed50"):
        with pytest.raises(InputError, match="axis_table"):
            plot.axis_table(wrong)._layout_of()
    assert texts(plot._layout_of(), "axis_table")[0] == "n"
    assert not texts(plot.axis_table(visible=False)._layout_of(), "axis_table")


def test_an_empty_label_leaves_the_name_out():
    plot = figure(CURVE, "resp", x="dose")
    assert "resp, mean (95% CI)" in texts(plot._layout_of(), "axis_labels")
    page = plot.y_axis(label="")._layout_of()
    assert texts(page, "axis_labels") == ["dose"]


def test_percent_adds_only_the_sign():
    ask = {"x": "dose", "event": {"resp": ">5"}}
    plain, signs = figure(CURVE, **ask), figure(CURVE, **ask).y_axis(format="percent")
    ticks = [p._layout_of().plots[0].y.texts for p in (plain, signs)]
    assert ticks[1] == [f"{t}%" for t in ticks[0]]


def test_a_selection_without_rows_is_an_error():
    with pytest.raises(InputError, match="where=: no rows are left"):
        figure(CURVE, "resp", x="dose", where={"resp": ">1000"})


def test_dates_are_not_doses():
    data = made(4).assign(day=pd.date_range("2024-01-01", periods=4))
    with pytest.raises(InputError, match="it holds dates"):
        figure(data, "y", x="day")


def test_equal_distances_are_possible():
    plot = figure(CURVE, "resp", x="dose", fit="emax").x_axis(scale="equal")
    page = plot._layout_of()
    np.testing.assert_allclose(np.diff(page.plots[0].x.scale(DOSES), 2), 0, atol=1e-9)
    assert "not drawn to scale" in " ".join(page.notes)


# ---- data that are not as usual


def test_missing_values_are_counted():
    data = CURVE.astype({"resp": float, "dose": float})
    data.loc[0, "resp"] = np.nan
    data.loc[[1, 2], "dose"] = np.nan
    plot = figure(data, "resp", x="dose", id="id")
    said = "3 of 84 subjects are not shown: 2 with missing dose, 1 with missing resp"
    assert said in note(plot)
    assert plot.numbers["n"].sum() == 81


def test_a_model_that_is_not_there_is_said():
    line = CURVE.assign(resp=CURVE["dose"] * 1.0 + np.resize([-1, 1], len(CURVE)))
    plot = figure(line, "resp", x="dose", fit="emax", id="id")
    assert "No curve: the maximum effect cannot" in note(plot)
    assert not drawn(plot, "fit_lines") and "Curve =" not in note(plot)
    two = CURVE[CURVE["dose"] < 10]
    plot = figure(two, "resp", x="dose", fit="emax", id="id")
    assert "No curve: too few doses." in note(plot)
    some = trial().assign(dose=lambda d: d["dose"].where(d["sex"] == "Men", 1))
    plot = figure(some, "y", x="dose", by="sex", fit="emax")
    assert "No curve for Women: too few doses." in note(plot)
    assert len(drawn(plot, "fit_lines")) == 1
    assert "NE" in texts(plot._layout_of())


def test_a_point_without_an_interval_is_said():
    data = pd.DataFrame({"dose": [0, 1, 1, 1], "y": [1, 2, 3, 4]})
    plot = figure(data, "y", x="dose")
    assert "1 point has no error bar because of too few distinct values." in plot.notes
    assert len(points(plot)) == 2


@pytest.mark.parametrize("groups", [1, 2, 3, 5, 8, 12])
@pytest.mark.parametrize("scale", ["linear", "log"])
def test_one_to_twelve_groups(groups, scale):
    plot = figure(made(480, groups), "y", x="dose", by="arm", id="id")
    page = plot.x_axis(scale=scale)._layout_of()
    assert len(plot.numbers) == 4 * groups and plot.numbers["n"].sum() == 480
    assert faults(page) == []


def test_groups_stand_beside_each_other():
    plot = figure(made(400), "y", x="dose", by="arm").x_axis(scale="log")
    asides = {m.aside for m in drawn(plot, "error_bars")}
    assert len(asides) == 2 and sum(asides) == pytest.approx(0)


def test_an_empty_cell_can_mean_no_event():
    data = pd.DataFrame({"dose": [0] * 4 + [5] * 4, "why": [None] * 8})
    data.loc[[0, 5, 6], "why"] = ["Side", "Side", "Moved"]
    ask = {"x": "dose", "event": {"why": "Side"}}
    plot = figure(data, **ask, empty="no")
    assert plot.numbers["n"].tolist() == [4, 4]
    assert plot.numbers["value"].tolist() == [25, 25]
    assert "Missing values are counted as no event." in plot.notes
    assert figure(data, **ask).numbers["n"].tolist() == [1, 2]
    only = data.assign(why=data["why"].replace("Moved", None))
    with pytest.raises(InputError, match='add empty="no"'):
        figure(only, **ask)


@pytest.mark.parametrize("rows", [0, 1, 2])
@pytest.mark.parametrize("fit", [None, "emax"])
def test_very_few_subjects(rows, fit):
    page = figure(made(400).head(rows), "y", x="dose", id="id", fit=fit)._layout_of()
    assert faults(page) == []
    assert ("No values" in texts(page)) == (rows == 0)
    assert "0" not in texts(page, "axis_table")


@pytest.mark.parametrize("wide", ["89mm", 5, 10])
@pytest.mark.parametrize("fontsize", [5, 9, 12])
def test_long_names(wide, fontsize):
    data = made(200).assign(arm=lambda d: d["arm"] + " " + LONG)
    for more in ({"by": "arm"}, {"panels": "arm"}):
        plot = figure(data, "y", x="dose", labels={"y": LONG, "dose": LONG}, **more)
        page = plot.font(fontsize=fontsize).layout(width=wide, height=8)._layout_of()
        assert faults(page) == []


def test_two_rows_of_a_subject_are_refused():
    with pytest.raises(InputError, match="several rows"):
        figure(pd.concat([CURVE, CURVE]), "resp", x="dose", id="id")


@pytest.mark.parametrize(
    ("more", "say"),
    [
        ({}, "or say who responded, event="),
        ({"y": "resp", "event": {"resp": 1}}, "not both"),
        ({"y": "resp", "fit": "linear"}, "fit="),
        ({"event": {"resp": 1}, "fit": "emax"}, "fit= needs numeric values"),
        ({"y": "resp", "empty": "no"}, "empty= belongs to event="),
        ({"y": "resp", "x": None}, "x="),
        ({"y": "resp", "x": "minus"}, "below 0"),
        ({"y": "resp", "x": "name"}, "must be numeric"),
        ({"y": "resp", "apart": "Old"}, "apart="),
    ],
)
def test_errors_say_what_to_write(more, say):
    ask = {"x": "dose", "id": "id"} | more
    data = CURVE.assign(minus=-CURVE["dose"], name="Dose " + CURVE["dose"].astype(str))
    with pytest.raises(InputError, match=say):
        figure(data, **ask)
