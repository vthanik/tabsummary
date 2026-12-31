"""Bland-Altman plot: points as in the data, lines and bands as computed in R."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from odd import LONG, expected, in_order, made, points, read
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
LABS = LABS.assign(start=LABS["value"] - LABS["change"])
BOTH = LABS.dropna(subset=["value", "start"])
SUBJECTS = ts.subject_data(
    read("plot_people"), id="id", by="group", levels={"group": ARMS}
)
R = expected("plot_points")
THREE = ("lower", "bias", "upper")


def check_lines(ax, test: str) -> None:
    drawn = [v.get_ydata()[0] for v in ax.lines if v.get_linewidth() == 1.0]
    np.testing.assert_allclose(drawn, [R[test, k] for k in THREE])
    bands = [(p.get_y(), p.get_y() + p.get_height()) for p in ax.patches]
    want = [(R[test, f"{k} low"], R[test, f"{k} high"]) for k in THREE]
    np.testing.assert_allclose(bands, want)
    said = " ".join(t.get_text() for t in ax.texts).replace("\N{MINUS SIGN}", "-")
    for k in THREE:
        assert f"{R[test, k]:.1f}" in said
        assert f"({R[test, f'{k} low']:.1f}, {R[test, f'{k} high']:.1f})" in said


def test_points_and_lines_as_r() -> None:
    plot = SUBJECTS.plot.bland_altman(LABS, "value", "start")
    want = pd.DataFrame(
        {
            "x": (BOTH["value"] + BOTH["start"]) / 2,
            "y": BOTH["value"] - BOTH["start"],
        }
    )
    np.testing.assert_allclose(points(plot.axes), in_order(want))
    check_lines(plot.axes, "agree")
    numbers = plot.numbers.set_index("what").loc[["lower limit", "upper limit"]]
    np.testing.assert_allclose(
        numbers["low"], [R["agree", "lower low"], R["agree", "upper low"]]
    )
    assert f"n = {len(BOTH)}." in plot.notes
    seen = words(plot.figure)
    for name, n in BOTH.groupby("group").size().items():
        assert f"{name} (n = {n})" in seen
    check_readable(plot)


def test_percent_as_r() -> None:
    plot = SUBJECTS.plot.bland_altman(LABS, "value", "start", percent=True)
    check_lines(plot.axes, "agree percent")
    assert plot.axes.get_ylabel().endswith("(% of the mean)")


def test_each_panel_has_its_own_lines() -> None:
    plot = SUBJECTS.plot.bland_altman(LABS, "value", "start", panels="group")
    for ax, name in zip(plot.axes, ARMS, strict=True):
        check_lines(ax, f"agree {name}")
        n = (BOTH["group"] == name).sum()
        assert ax.get_title(loc="left") == f"{name} (n = {n})"
        assert len(points(ax)) == n
    check_readable(plot)


def test_notes() -> None:
    data = pd.DataFrame({"a": [1, 2, 3, 5, None, 1], "b": [2, 2, 1, 5, 1, -1]})
    plot = ts.plot.bland_altman(data, "a", "b", percent=True)
    assert plot.notes[0] == (
        "2 of 6 subjects are not shown: 1 with missing a, 1 with a mean of 0."
    )
    plot = ts.plot.bland_altman(made(30), "x", "y", y_axis={"max": 1})
    assert any("Upper limit" in t and "outside the axis range" in t for t in plot.notes)
    check_readable(plot)
    twice = pd.concat([made(20), made(20, seed=2)])
    plot = ts.plot.bland_altman(twice, "x", "y", id="id")
    assert any("too narrow" in t for t in plot.notes)


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4, 500])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_of_subjects(n: int, groups: int) -> None:
    data = made(n, groups)
    if n == 500:
        data.loc[7, "y"] = 2000.0  # the three texts would lie on each other
    plot = ts.plot.bland_altman(data, "x", "y", by="arm" if n else None)
    check_readable(plot)
    assert len(points(plot.axes)) == max(n - 1, 0)
    few = "Limits of agreement not calculated because of too few points." in plot.notes
    assert few == (n < 4)


def test_equal_methods_and_long_names() -> None:
    data = made(30)
    plot = ts.plot.bland_altman(data, "x", "x")
    assert plot.numbers.query("what == 'mean difference'")["difference"].item() == 0
    check_readable(plot)
    data["arm"] += " " + LONG
    for more in ({"by": "arm"}, {"panels": "arm"}):
        names = {"x": LONG, "y": LONG}
        check_readable(ts.plot.bland_altman(data, "x", "y", labels=names, **more))


def test_errors_say_what_to_write() -> None:
    with pytest.raises(InputError, match="the other method"):
        ts.plot.bland_altman(made(5), "x")
    with pytest.raises(InputError, match="total= has no meaning"):
        ts.plot.bland_altman(made(5), "x", "y", total=True)
    below = made(5).assign(x=-3.0, y=-2.0)
    with pytest.raises(InputError, match="percent=True needs values above 0"):
        ts.plot.bland_altman(below, "x", "y", percent=True)


def test_labels_of_the_call_win_over_the_subject_data() -> None:
    people = ts.subject_data(
        read("plot_people"), id="id", by="group", labels={"group": "Old name"}
    )
    marks = {"A": {"where": {"id": ["701-1015"]}}}
    for labels, want in ((None, "Old name"), ({"group": "Arm"}, "Arm")):
        plot = people.plot.bland_altman(
            LABS, "start", "value", labels=labels, marks=marks
        )
        assert want in words(plot.figure)
