"""Dose response: each mean, percent and curve point as in R, each n counted."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from odd import LONG, expected, made, points, read
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError

CURVE = read("models_curve")
CURVE["id"] = range(len(CURVE))
DOSES = sorted(CURVE["dose"].unique())
R = expected("plot_points")
THREE = ("value", "low", "high")


def trial(n: int = 300) -> pd.DataFrame:
    """Made-up subjects of two groups at five doses, and an active drug."""
    rng = np.random.default_rng(4)
    out = pd.DataFrame({"id": range(n), "dose": rng.choice([0, 1, 2.5, 5, 10], n)})
    out["sex"] = rng.choice(["Women", "Men"], n)
    out["y"] = 2 + 8 * out["dose"] / (2 + out["dose"]) + rng.normal(0, 3, n)
    out["arm"] = np.where(np.arange(n) % 6 == 0, "Active drug", "New drug")
    out.loc[out["arm"] == "Active drug", "dose"] = np.nan
    return out


def bars(ax) -> list[tuple[float, float, float]]:
    found = [v.get_xydata() for v in ax.lines if v.get_marker() == "_"]
    return sorted((x[0][0], x[0][1], x[1][1]) for x in found)


def test_means_and_intervals_as_r() -> None:
    plot = ts.plot.dose_response(CURVE, "resp", dose="dose", id="id")
    want = [[R[f"dose_response mean {d}", k] for k in THREE] for d in DOSES]
    drawn = points(plot.axes, ["o"])
    np.testing.assert_allclose(drawn[:, 0], DOSES)
    np.testing.assert_allclose(drawn[:, 1], [w[0] for w in want], rtol=1e-8)
    np.testing.assert_allclose(
        bars(plot.axes), [[d, *w[1:]] for d, w in zip(DOSES, want, strict=True)]
    )
    np.testing.assert_allclose(plot.numbers[list(THREE)], want)
    assert "12 (0), 12 (5), 12 (10)" in " ".join(plot.notes)
    check_readable(plot)


def test_percents_and_intervals_as_r() -> None:
    data = CURVE.assign(yes=np.where(CURVE["resp"] > 5, "Y", "N"))
    plot = ts.plot.dose_response(data, dose="dose", event={"yes": "Y"}, id="id")
    want = [[R[f"dose_response percent {d}", k] for k in THREE] for d in DOSES]
    np.testing.assert_allclose(plot.numbers[list(THREE)], want, atol=1e-9)
    np.testing.assert_allclose(points(plot.axes, ["o"])[:, 1], [w[0] for w in want])
    assert "Wilson" in " ".join(plot.notes)
    check_readable(plot)


@pytest.mark.parametrize("log", [False, True])
def test_the_curve_is_the_model_of_r(log: bool) -> None:
    more = {"x_axis": "log"} if log else {}
    plot = ts.plot.dose_response(
        CURVE, "resp", dose="dose", fit="emax", id="id", **more
    )
    line = next(v for v in plot.axes.lines if len(v.get_xdata()) > 100)
    x, y = line.get_data()
    band = plot.axes.collections[0].get_paths()[0].vertices
    for d in (30, 100, 200) if log else (0, 30, 100, 200):
        value, low, high = (R[f"dose_response curve {d}", k] for k in THREE)
        assert np.interp(d, x, y) == pytest.approx(value, abs=0.003)
        at = band[np.abs(band[:, 0] - d) <= np.abs(band[:, 0] - d).min() + 1e-9][:, 1]
        assert (at.min(), at.max()) == pytest.approx((low, high), abs=0.06)
    assert x.min() == (5 if log else 0)
    assert x.max() == 200
    half, low, high = (R["dose_response ed50", k] for k in THREE)
    assert f"{half:.1f} (95% CI {low:.1f}, {high:.1f})" in " ".join(plot.notes)
    check_readable(plot)


def test_dose_0_has_a_place_on_a_log_axis() -> None:
    plot = ts.plot.dose_response(CURVE, "resp", dose="dose", x_axis="log", id="id")
    x = points(plot.axes, ["o"])[:, 0]
    assert 0 < x[0] < 5
    np.testing.assert_allclose(x[1:], DOSES[1:])
    names = [t.get_text() for t in plot.axes.get_xticklabels()]
    ticks = dict(zip(names, plot.axes.get_xticks(), strict=True))
    assert ticks["0"] == pytest.approx(x[0])
    assert ticks["25"] == 25
    assert "Dose 0 is placed at the left end" in " ".join(plot.notes)
    assert plot.numbers["dose"].iloc[0] == 0


def test_groups_and_a_drug_apart() -> None:
    data = trial()
    plot = ts.plot.dose_response(
        data,
        "y",
        dose="dose",
        by="sex",
        fit="emax",
        apart={"arm": "Active drug"},
        id="id",
    )
    ax = plot.axes
    new = data[data["arm"] == "New drug"]
    for sex, mark in (("Men", "o"), ("Women", "s")):
        drawn = points(ax, [mark])
        means = new[new["sex"] == sex].groupby("dose")["y"].mean()
        np.testing.assert_allclose(drawn[:5, 0], means.index, atol=0.11)
        np.testing.assert_allclose(drawn[:5, 1], means)
        other = data[(data["sex"] == sex) & (data["arm"] == "Active drug")]
        assert drawn[5, 0] > 10
        assert drawn[5, 1] == pytest.approx(other["y"].mean())
        one = new[new["sex"] == sex]
        fit = ts.stat.emax(one["y"], one["dose"])
        half = next(r for r in fit.estimates if r.columns == ("ED50",))
        want = half.estimate, half.conf_low, half.conf_high
        have = plot.numbers.query("group == @sex")[["ed50", "ed50_low", "ed50_high"]]
        np.testing.assert_allclose(have, [want] * 6)
        text = "{:.2f} ({:.2f}, {:.2f})".format(*want).replace("-", "\N{MINUS SIGN}")
        assert text in words(plot.figure)
    counts = data.groupby(["sex", data["dose"].fillna(99)]).size()
    seen = words(plot.figure)
    for sex in ("Men", "Women"):
        text = [str(v) for v in counts[sex]]
        starts = [i for i, w in enumerate(seen) if w == sex]
        assert any(seen[i + 1 : i + 7] == text for i in starts)
    assert max(v.get_xdata().max() for v in ax.lines if len(v.get_xdata()) > 100) == 10
    check_readable(plot)


def test_treatments_that_are_doses_make_one_line() -> None:
    data = CURVE.assign(arm="Dose " + CURVE["dose"].astype(str))
    people = ts.subject_data(data, id="id", by="arm")
    plot = people.plot.dose_response("resp", dose="dose")
    np.testing.assert_allclose(points(plot.axes, ["o"])[:, 0], DOSES)
    assert set(plot.numbers["n"]) == {12}


def test_single_subjects_are_all_there() -> None:
    plot = ts.plot.dose_response(CURVE, "resp", dose="dose", subjects=True, id="id")
    cloud = next(v for v in plot.axes.lines if len(v.get_xdata()) == len(CURVE))
    want = CURVE[["dose", "resp"]].to_numpy(float)
    np.testing.assert_allclose(cloud.get_xydata(), want)
    check_readable(plot)


def test_panels() -> None:
    data = trial().query("arm == 'New drug'")
    plot = ts.plot.dose_response(
        data, "y", dose="dose", panels="sex", fit="emax", id="id"
    )
    assert len(plot.figure.axes) == 2
    for ax, sex in zip(plot.figure.axes, ("Men", "Women"), strict=True):
        means = data[data["sex"] == sex].groupby("dose")["y"].mean()
        np.testing.assert_allclose(points(ax, ["o"])[:, 1], means)
        counts = data[data["sex"] == sex].groupby("dose").size()
        assert f"n (dose) of {sex}: {counts.iloc[0]} (0)" in " ".join(plot.notes)
    assert "for Men; " in " ".join(plot.notes)
    check_readable(plot)


def test_missing_values_are_counted() -> None:
    data = CURVE.astype({"resp": float, "dose": float})
    data.loc[0, "resp"] = np.nan
    data.loc[[1, 2], "dose"] = np.nan
    plot = ts.plot.dose_response(data, "resp", dose="dose", id="id")
    text = " ".join(plot.notes)
    assert (
        "3 of 84 subjects are not shown: 2 with missing dose, 1 with missing "
        "resp" in text
    )
    assert plot.numbers["n"].sum() == 81


def test_a_model_that_is_not_there_is_said() -> None:
    line = CURVE.assign(resp=CURVE["dose"] * 1.0 + np.resize([-1, 1], len(CURVE)))
    plot = ts.plot.dose_response(line, "resp", dose="dose", fit="emax", id="id")
    assert "No curve: the maximum effect cannot" in " ".join(plot.notes)
    assert not any(len(v.get_xdata()) > 100 for v in plot.axes.lines)
    two = CURVE[CURVE["dose"] < 10]
    plot = ts.plot.dose_response(two, "resp", dose="dose", fit="emax", id="id")
    assert "No curve: too few doses." in plot.notes


@pytest.mark.parametrize("groups", range(1, 9))
@pytest.mark.parametrize("axis", ["linear", "log"])
def test_one_to_eight_groups(groups: int, axis: str) -> None:
    data = made(400, groups)
    data["dose"] = np.repeat([0, 1, 3, 10], 100)
    more = {"x_axis": "log"} if axis == "log" else {}
    plot = ts.plot.dose_response(data, "y", dose="dose", by="arm", id="id", **more)
    assert len(plot.numbers) == 4 * groups
    assert plot.numbers["n"].sum() == 399
    check_readable(plot)


def test_a_label_after_mean_has_a_small_letter() -> None:
    labels = {"y": "Change from Start"}
    plot = ts.plot.dose_response(trial(60), "y", dose="dose", labels=labels)
    assert plot.axes.get_ylabel() == "Mean change from start, 95% CI"


def test_an_empty_cell_can_mean_no_event() -> None:
    data = pd.DataFrame({"dose": [0] * 4 + [5] * 4, "why": [None] * 8})
    data.loc[[0, 5, 6], "why"] = ["Side", "Side", "Moved"]
    ask = {"dose": "dose", "event": {"why": "Side"}}
    plot = ts.plot.dose_response(data, **ask, empty="no")
    assert plot.numbers["n"].to_list() == [4, 4]
    assert plot.numbers["value"].to_list() == [25, 25]
    assert "Missing values are counted as no event." in plot.notes
    plot = ts.plot.dose_response(data, **ask)
    assert plot.numbers["n"].to_list() == [1, 2]
    only = data.assign(why=data["why"].replace("Moved", None))
    with pytest.raises(InputError, match='add empty="no"'):
        ts.plot.dose_response(only, **ask)


@pytest.mark.parametrize("rows", [0, 1, 2])
@pytest.mark.parametrize("fit", [None, "emax"])
def test_very_few_subjects(rows: int, fit: str | None) -> None:
    data = made(400).assign(dose=5).head(rows)
    check_readable(ts.plot.dose_response(data, "y", dose="dose", id="id", fit=fit))


def test_long_names() -> None:
    data = made(200).assign(dose=np.repeat([0, 1, 3, 10], 50))
    data["arm"] = data["arm"].replace("Group 1", LONG)
    plot = ts.plot.dose_response(
        data, "y", dose="dose", by="arm", id="id", labels={"y": LONG, "dose": LONG}
    )
    check_readable(plot)


@pytest.mark.parametrize(
    ("more", "say"),
    [
        ({}, "name the numbers"),
        ({"value": "resp", "event": {"resp": 1}}, "Only one"),
        ({"value": "resp", "fit": "linear"}, "fit"),
        ({"event": {"resp": 1}, "fit": "emax"}, "need numbers"),
        ({"value": "resp", "empty": "no"}, "empty= belongs to event="),
        ({"value": "resp", "dose": None}, "dose="),
        ({"value": "resp", "dose": "minus"}, "below 0"),
    ],
)
def test_wrong_questions(more: dict, say: str) -> None:
    ask = {"dose": "dose", "id": "id"} | more
    data = CURVE.assign(minus=-CURVE["dose"])
    with pytest.raises(InputError, match=say):
        ts.plot.dose_response(data, **ask)


def test_two_rows_of_a_subject_are_refused() -> None:
    with pytest.raises(InputError, match="row"):
        ts.plot.dose_response(pd.concat([CURVE, CURVE]), "resp", dose="dose", id="id")


@pytest.mark.parametrize("rows", [["n", "mean"], "mean", {"n": "Subjects"}])
def test_only_the_number_of_subjects_stands_below(rows) -> None:
    said = {"value": "y", "dose": "dose"}
    with pytest.raises(InputError, match=r"numbers_below=: .* number of subjects"):
        ts.plot.dose_response(trial(), **said, numbers_below=rows)
    for fine in (True, "n", ["n"], False):
        plot = ts.plot.dose_response(trial(), **said, numbers_below=fine)
        assert ("n" in words(plot.pages[0])) == (fine is not False)
