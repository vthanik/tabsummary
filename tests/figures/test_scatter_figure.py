"""Scatter plot: points as in the data, lines, bands and correlations as in R."""

from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / f"{name}.csv")


R = {
    (r["test"], r["element"]): float(r["value"])
    for r in csv.DictReader(
        (ROOT / "expected" / "plot_points.csv").read_text().splitlines()
    )
}
PATIENTS = read("plot_people")
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
LABS = LABS.assign(start=LABS["value"] - LABS["change"])
SUBJECTS = ts.subject_data(PATIENTS, id="id", by="group", levels={"group": ARMS})
BODY = pd.DataFrame(
    {
        "height": [160, 165, 170, 171, 178, 180, 184, 190],
        "weight": [55, 61, 70, 66, 72, 79, 85, 90],
        "sex": ["Women", "Men"] * 4,
    }
)


def made(n: int, groups: int = 2, seed: int = 1) -> pd.DataFrame:
    """Made-up subjects with two measurements, one of them not complete."""
    rng = np.random.default_rng(seed)
    x = np.round(rng.lognormal(3.2, 0.4, n), 1)
    y = np.round(x * rng.lognormal(0.1, 0.35, n), 1)
    y[n // 2 : n // 2 + 1] = np.nan
    arm = [f"Group {i % groups + 1}" for i in range(n)]
    return pd.DataFrame({"id": np.arange(n), "arm": arm, "x": x, "y": y})


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def drawn(plot, panel=0) -> np.ndarray:
    """All places with a symbol, sorted."""
    found = marks(plot, "points", panel)
    out = [(a, b) for m in found for a, b in zip(m.x, m.y, strict=True)]
    return in_order(pd.DataFrame(out, columns=["x", "y"]))


def in_order(frame: pd.DataFrame) -> np.ndarray:
    out = frame.dropna().drop_duplicates().to_numpy(float)
    return out[np.lexsort((out[:, 1], out[:, 0]))]


def said(plot, part="add_stats") -> str:
    return " ".join(texts(plot._layout_of(), part))


def result(plot, statistic, group="All", panel=None) -> float:
    rows = plot.results
    here = (rows["statistic"] == statistic) & (rows["group"] == group)
    if panel is not None:
        here &= rows["panel"] == panel
    return float(rows[here]["value"].iloc[0])


def places_of_r(line, name, log=None) -> list[int]:
    """R was asked at three of 101 places from the first to the last value."""
    one = LABS[LABS["group"] == name].dropna(subset=["start", "value"])["start"]
    ends = np.array([one.min(), one.max()])
    at = np.linspace(*(np.log10(ends) if log else ends), 101)[[0, 39, 100]]
    return [int(np.argmin(abs(line.x - v))) for v in (10**at if log else at)]


def want(test: str, name: str) -> list[float]:
    return [R[test, f"{name}{i}"] for i in (1, 2, 3)]


# ---- the points


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_points_and_who_is_missing(engine):
    data = LABS if engine == "pandas" else pl.from_pandas(LABS)
    plot = SUBJECTS.plot.scatter(data, "start", "value")
    both = LABS[["start", "value"]].dropna()
    np.testing.assert_allclose(drawn(plot), in_order(both))
    assert type(plot.numbers).__module__.startswith(engine)
    assert len(plot.numbers) == len(both)
    assert plot.notes[0].startswith(
        f"{len(PATIENTS) - len(both)} of {len(PATIENTS)} subjects are not shown"
    )
    assert faults(plot._layout_of()) == []


def test_several_points_at_one_place_are_one_larger_symbol():
    """A scale from 1 to 5 gives 25 places for any number of patients."""
    data = pd.DataFrame({"x": [1] * 9 + [2, 2, 3], "y": [1] * 9 + [2, 2, 3]})
    plot = ts.plot.scatter(data, "x", "y")
    found = {
        float(a): float(s) for m in marks(plot, "points")
        for a, s in zip(m.x, m.sizes, strict=True)
    }  # fmt: skip
    # The area shows how many.
    assert found == pytest.approx({1.0: 3.0, 2.0: 2**0.5, 3.0: 1.0})
    note = "Larger symbols = up to 9 points at the same position."
    assert note in " ".join(plot.notes)
    assert len(plot.numbers) == 12, "each point has its row"
    alone = ts.plot.scatter(BODY, "height", "weight")
    assert "Larger symbols" not in " ".join(alone.notes)
    assert "Larger symbols" not in " ".join(plot.points(visible=False).notes)


def test_the_symbols_of_a_crowded_place_stay_small_enough():
    data = pd.DataFrame({"x": [1] * 500 + [2], "y": [1] * 500 + [2]})
    sizes = np.concatenate(
        [m.sizes for m in marks(ts.plot.scatter(data, "x", "y"), "points")]
    )
    assert sizes.max() < 5 and sizes.min() == 1.0


def test_no_group_covers_another():
    """The second group was drawn over the first."""
    plot = ts.plot.scatter(made(200), "x", "y", by="arm")
    order = [m.group for m in marks(plot, "points")]
    assert order[0] != order[-1] and order[-1] != order[-2] and order[-3] == order[-1]
    assert order.count("Group 1") > 3


def test_a_small_symbol_lies_on_a_large_one():
    data = pd.DataFrame({"x": [1] * 9 + [1, 2], "y": 1, "arm": ["A"] * 9 + ["B"] * 2})
    for arms in ("AB", "BA"):
        plot = ts.plot.scatter(data, "x", "y", by="arm", levels={"arm": [*arms]})
        assert marks(plot, "points")[0].group == "A"


def test_a_page_in_a_browser_says_who_a_point_is():
    data = made(6).assign(id=[f"P-{i}" for i in range(6)])
    svg = ts.plot.scatter(data, "x", "y", id="id")._bytes("svg").decode()
    first = data.iloc[0]
    assert f"<title>P-0: {first.x:g}, {first.y:g}</title>" in svg
    svg = ts.plot.scatter(data, "x", "y")._bytes("svg").decode()
    assert f"<title>{first.x:g}, {first.y:g}</title>" in svg


# ---- the line


@pytest.mark.parametrize("log", [None, "xy"])
def test_lines_and_bands_as_r(log):
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", fit="linear", log=log)
    for name in ARMS:
        test = f"scatter {'log' if log else 'straight'} {name}"
        (line,) = [m for m in marks(plot, "fit_lines") if m.group == name]
        (band,) = [m for m in marks(plot, "bands") if m.group == name]
        at = places_of_r(line, name, log)
        for found, k in ((line.y, "line"), (band.y, "low"), (band.y2, "high")):
            np.testing.assert_allclose(found[at], want(test, k))
        assert result(plot, "slope", name) == pytest.approx(R[test, "slope"])
    numbers = plot.numbers.query("group == 'Placebo'").sort_values("x")
    test = f"scatter {'log' if log else 'straight'} Placebo"
    np.testing.assert_allclose(
        numbers.iloc[0][["fit", "conf_low", "conf_high"]].astype(float),
        [want(test, k)[0] for k in ("line", "low", "high")],
    )
    logs = any("base 10 logarithms of start and value" in t for t in plot.notes)
    assert logs == (log == "xy")
    assert faults(plot._layout_of()) == []


def test_loess_as_r():
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", fit="loess")
    for name in ARMS:
        (line,) = [m for m in marks(plot, "fit_lines") if m.group == name]
        found = line.y[places_of_r(line, name)]
        np.testing.assert_allclose(
            found, want(f"scatter smooth {name}", "line"), rtol=1e-6
        )
    assert "LOESS" in " ".join(plot.notes)
    assert not marks(plot, "bands") and "conf_low" not in plot.numbers


def test_a_line_is_a_part_with_a_method():
    plot = ts.plot.scatter(BODY, "height", "weight", fit="linear")
    look = plot.fit_lines(color="red", linewidth=3, linestyle="dashed")._looks()
    assert look.look("fit_lines")["color"] == "red"
    hidden = plot.fit_lines(visible=False)
    assert not marks(hidden, "fit_lines") and marks(hidden, "bands")
    assert "Line =" not in " ".join(hidden.notes)
    bare = plot.bands(visible=False)
    assert marks(bare, "fit_lines") and not marks(bare, "bands")
    assert "for the mean" not in " ".join(bare.notes)


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda p: p.fit_lines(), 'fit="linear" or fit="loess"'),
        (lambda p: p.fit_lines(color="red"), 'fit="linear" or fit="loess"'),
        (lambda p: p.bands(), 'fit="linear"'),
        (lambda p: p.add_stats("slope"), 'needs fit="linear"'),
    ],
)
def test_a_line_must_be_calculated_first(call, says):
    """Otherwise the method would do nothing, and nobody knows why."""
    with pytest.raises(InputError, match=re.escape(says)):
        call(ts.plot.scatter(BODY, "height", "weight"))


def test_loess_has_no_band():
    with pytest.raises(InputError, match=re.escape('fit="linear"')):
        ts.plot.scatter(BODY, "height", "weight", fit="loess").bands()


def test_groups_without_a_line_are_named():
    data = made(30).assign(x=lambda d: d["x"].where(d["arm"] != "Group 1", 5.0))
    plot = ts.plot.scatter(data, "x", "y", by="arm", fit="linear")
    assert "No line can be calculated for Group 1." in plot.notes
    assert {m.group for m in marks(plot, "fit_lines")} == {"Group 2"}
    alone = ts.plot.scatter(BODY[:2], "height", "weight", fit="linear")
    assert "No line can be calculated." in alone.notes
    assert "NE" in said(plot)


@pytest.mark.parametrize("log", [None, "x", "y"])
def test_the_line_at_each_point(log):
    data = BODY.assign(height=BODY["height"] - (0 if log else 175))
    plot = ts.plot.scatter(data, "height", "weight", fit="linear", log=log)
    x, y = (
        np.log10(data[c]) if which == log else data[c]
        for which, c in (("x", "height"), ("y", "weight"))
    )
    line = np.polyval(np.polyfit(x, y, 1), x)
    np.testing.assert_allclose(plot.numbers["fit"], 10**line if log == "y" else line)


def test_a_curve_on_a_log_axis_is_smooth():
    data = pd.DataFrame({"x": [1, 10, 100, 1000], "y": [1, 2, 3, 5]})
    plot = ts.plot.scatter(data, "x", "y", fit="linear").x_axis(scale="log")
    (line,) = marks(plot, "fit_lines")
    assert ((line.x > 1) & (line.x < 10)).sum() > 10


# ---- the statistics


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlation_as_r(method):
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", correlation=method)
    for name in ARMS:
        assert result(plot, "r", name) == pytest.approx(R[f"scatter r {name}", method])
        assert f"{R[f'scatter r {name}', method]:.2f} (" in said(plot)
    assert method.capitalize() in " ".join(plot.notes)
    assert ("tau-b" in said(plot)) == (method == "kendall")


def test_one_group_has_its_statistics_too():
    plot = ts.plot.scatter(BODY, "height", "weight", fit="linear")
    x, y = BODY["height"], BODY["weight"]
    slope, start = np.polyfit(x, y, 1)
    r = np.corrcoef(x, y)[0, 1]
    for word, value in {
        "n": 8, "r": r, "slope": slope, "intercept": start, "r squared": r * r,
    }.items():  # fmt: skip
        assert result(plot, word) == pytest.approx(value), word
    assert result(plot, "slope ci low") < slope < result(plot, "slope ci high")
    seen = said(plot)
    assert all(v in seen for v in ("n", "r (95% CI)", "p-value", "Slope (95% CI)"))
    more = plot.add_stats("intercept", "r squared")
    assert "Intercept" in said(more) and "0.97" not in said(more)
    assert "correlation" not in " ".join(more.notes)


def test_hidden_statistics_take_their_notes_along():
    plot = ts.plot.scatter(BODY, "height", "weight")
    assert any("Pearson" in n for n in plot.notes)
    bare = plot.add_stats(visible=False)
    assert bare.notes == () and not texts(bare._layout_of(), "add_stats")
    assert "r" in set(bare.results["statistic"])


def test_the_confidence_level_is_everywhere():
    plot = ts.plot.scatter(BODY, "height", "weight", fit="linear", confidence=0.9)
    assert "r (90% CI)" in said(plot) and "Slope (90% CI)" in said(plot)
    assert "90% CI" in " ".join(plot.notes)
    assert "95%" not in said(plot) + " ".join(plot.notes)


def test_panels_have_one_row_each():
    plot = SUBJECTS.plot.scatter(LABS, "start", "value", panels="group")
    page = plot._layout_of()
    assert "All" not in texts(page)
    for i, name in enumerate(sorted(ARMS, key=ARMS.index)):
        one = LABS[LABS["group"] == name][["start", "value"]]
        np.testing.assert_allclose(drawn(plot, i), in_order(one))
        assert texts(page, "legend").count(name) == 1
    assert faults(page) == []


def test_several_rows_of_a_subject():
    data = pd.concat([made(20), made(20, seed=2)])
    plot = ts.plot.scatter(data, "x", "y", id="id")
    assert any("treat all points as independent" in t for t in plot.notes)
    assert "2 of 40 records are not shown: 2 with missing y." in plot.notes


# ---- the axes


def test_the_same_unit_gives_a_square_with_a_line_at_equal_values():
    names = {"x": "Scale A (kg)", "y": "Scale B (kg)"}
    plot = ts.plot.scatter(made(30), "x", "y", labels=names)
    (p,) = plot._layout_of().plots
    assert p.wide == pytest.approx(p.high, abs=1)
    assert (p.x.scale.low, p.x.scale.high) == (p.y.scale.low, p.y.scale.high)
    (line,) = marks(plot, "reflines")
    np.testing.assert_allclose(line.x, line.y)
    assert "Thin line = line of identity." in " ".join(plot.notes)
    assert not marks(plot.reflines(visible=False), "reflines")
    close = plot.x_axis(limits=(20, 40)).y_axis(limits=(20, 40))
    assert "reference line" not in " ".join(close.notes)
    other = ts.plot.scatter(made(30), "x", "y", labels={**names, "y": "Height (cm)"})
    assert not marks(other, "reflines")


def test_the_same_unit_with_far_values_leaves_the_axes_alone():
    data = made(30).assign(y=lambda d: d["y"] * 50)
    names = {"x": "Scale A (kg)", "y": "Scale B (kg)"}
    assert not marks(ts.plot.scatter(data, "x", "y", labels=names), "reflines")


def test_a_band_has_room_but_not_all_of_it():
    plot = ts.plot.scatter(BODY, "height", "weight", fit="linear")
    assert "Outside" not in " ".join(plot.notes)
    three = pd.DataFrame({"x": [1, 2, 3], "y": [1, 3, 2]})
    plot = ts.plot.scatter(three, "x", "y", fit="linear")
    side = plot._layout_of().plots[0].y.scale
    assert side.high - side.low < 2 * 2, "its points fill at least half of the plot"
    assert "Outside the range of the axes: a part of the bands." in plot.notes


def test_a_logarithm_leaves_out_zero_and_says_so():
    data = made(20)
    data.loc[0, "x"], data.loc[1, "x"] = 0, -4
    plot = ts.plot.scatter(data, "x", "y", fit="linear", log="x")
    assert plot._layout_of().plots[0].x.scale.log
    assert not plot._layout_of().plots[0].y.scale.log
    assert "2 with x of 0 or less" in plot.notes[0]
    assert "1 with missing y" in plot.notes[0]
    keep = data[data["x"] > 0].dropna()
    slope = np.polyfit(np.log10(keep["x"]), keep["y"], 1)[0]
    assert result(plot, "slope") == pytest.approx(slope)


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_dates_are_an_axis_of_dates(engine):
    data = made(12).assign(day=pd.date_range("2026-01-05", periods=12, freq="7D"))
    data = data if engine == "pandas" else pl.from_pandas(data)
    plot = ts.plot.scatter(data, "day", "y", fit="linear")
    page = plot._layout_of()
    assert page.plots[0].x.axis.kind == "date" and faults(page) == []
    assert "Slope per day (95% CI)" in said(plot)
    day = pd.DataFrame(plot.numbers.to_dict() if engine == "pandas"
                       else plot.numbers.to_dict(as_series=False))["x"]  # fmt: skip
    assert pd.Timestamp(day.iloc[0]) == pd.Timestamp("2026-01-05")


# ---- the subjects and their groups


def test_the_subjects_are_the_data():
    plot = SUBJECTS.plot.scatter("age", "age")
    assert len(plot.numbers) == len(read("plot_people"))


def test_the_labels_of_the_call_win_over_the_subject_data():
    people = ts.subject_data(
        read("plot_people"), id="id", by="group", labels={"group": "Old name"}
    )
    for labels, want in ((None, "Old name"), ({"group": "Arm"}, "Arm")):
        plot = people.plot.scatter(LABS, "start", "value", labels=labels)
        assert want in texts(plot._layout_of(), "legend")


def test_twenty_groups_have_twenty_looks():
    data = made(100).assign(arm=[f"Arm {i % 20:02d}" for i in range(100)])
    page = ts.plot.scatter(data, "x", "y", by="arm")._layout_of()
    assert faults(page) == []
    looks = [k.entry.own for k in page.keys]
    assert len({(own["color"], own["marker"]) for own in looks}) == len(looks) == 20


# ---- strange data


@pytest.mark.parametrize("n", [0, 1, 2, 3, 500])
@pytest.mark.parametrize("groups", [1, 8, 12])
@pytest.mark.parametrize("fit", ["linear", "loess"])
def test_odd_numbers_of_subjects(n, groups, fit):
    data = made(n, groups)
    plot = ts.plot.scatter(data, "x", "y", by="arm" if n else None, fit=fit)
    assert faults(plot._layout_of()) == []
    assert len(plot.numbers) == max(n - 1, 0)
    if n < 2:
        assert "No values" in texts(plot._layout_of())


@pytest.mark.parametrize("more", [{"by": "arm"}, {"panels": "arm"}])
@pytest.mark.parametrize("size", [5, 8, 12])
@pytest.mark.parametrize("wide", [5.0, 7.2])
def test_long_names_and_other_sizes(more, size, wide):
    data = made(30).assign(arm=lambda d: d["arm"] + " " + LONG)
    plot = ts.plot.scatter(
        data, "x", "y", fit="linear", labels={"x": LONG, "y": LONG}, **more
    )
    page = plot.font(fontsize=size).layout(width=wide)._layout_of()
    assert faults(page) == []


def test_a_narrow_figure():
    plot = ts.plot.scatter(BODY, "height", "weight", by="sex", fit="linear")
    assert faults(plot.layout(width=3.5)._layout_of()) == []


def test_all_values_equal():
    data = made(30).assign(x=5.0, y=7.0)
    plot = ts.plot.scatter(data, "x", "y", by="arm", fit="linear")
    assert "NE" in said(plot) and faults(plot._layout_of()) == []


def test_points_of_the_user_get_a_name_in_the_legend():
    """Before, the words were marks={"Died": {...}}."""
    plot = ts.plot.scatter(BODY, "height", "weight", by="sex", fit="linear")
    more = plot.add_points(
        BODY[:2], x="height", y="weight", label="Died", marker="star", color="black"
    )
    seen = texts(more._layout_of(), "legend")
    assert "Died" in seen and {"Women", "Men"} <= {*seen}
    assert said(more) == said(plot), "the results stay"
    one = ts.plot.scatter(BODY, "height", "weight")
    more = one.add_points(BODY[:2], x="height", y="weight", label="Died")
    assert said(more) == said(one)
    assert "Died" in texts(more._layout_of(), "legend")


# ---- errors


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda s: s(BODY, "height"), "name a variable with y"),
        (lambda s: s("height", BODY, "weight"), "Write the table first"),
        (lambda s: s(BODY, "heigth", "weight"), "Did you mean 'height'"),
        (lambda s: s(BODY, "sex", "weight"), "x"),
        (lambda s: s(BODY, "height", "weight", fit="curved"), "'linear'"),
        (lambda s: s(BODY, "height", "weight", fit=True), "'linear'"),
        (lambda s: s(BODY, "height", "weight", log="z"), "'xy'"),
        (lambda s: s(BODY, "height", "weight", correlation="rho"), "'spearman'"),
        (lambda s: s(BODY, "height", "weight", confidence=95), "confidence"),
        (lambda s: s(BODY, "height", "weight", panels=["sex"]), "one variable"),
        (lambda s: s(BODY, "height", "weight", panels="sax"), "Did you mean 'sex'"),
        (lambda s: s(BODY, "height", "weight").add_stats("tau"), "is not known here"),
    ],
)
def test_errors_say_what_to_write(call, says):
    with pytest.raises(InputError, match=re.escape(says)):
        call(ts.plot.scatter)


def test_no_rows_left():
    with pytest.raises(InputError, match="sex never holds 'X'"):
        ts.plot.scatter(BODY, "height", "weight", where={"sex": "X"})
    with pytest.raises(InputError, match="no rows are left"):
        ts.plot.scatter(BODY, "height", "weight", where={"height": ">900"})


def test_a_group_gets_its_own_type_of_line():
    plot = ts.plot.scatter(BODY, "height", "weight", by="sex", fit="linear")
    plot = plot.group("Men", linestyle="dashed")
    looks = {
        m.group: plot._looks().look(m.part, m.group, own=m.own)["linestyle"]
        for m in marks(plot, "fit_lines")
    }
    assert looks == {"Men": "dashed", "Women": "solid"}
