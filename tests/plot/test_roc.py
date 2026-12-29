"""ROC curve: each cut counted in pandas, areas and intervals as in R."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from odd import LONG, expected, made, points, read
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError, SummaryWarning

LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
LABS = LABS.assign(start=LABS["value"] - LABS["change"])
LABS = LABS.merge(read("plot_people")[["id", "sex"]], on="id")
BOTH = LABS.dropna(subset=["start", "value"])
MALE = {"sex": "M"}
R = expected("plot_points")


def curve(ax, i: int = 0) -> np.ndarray:
    found = [v for v in ax.lines if v.get_zorder() == 3]
    return found[i].get_xydata()


def counted(score: pd.Series, yes: pd.Series, low: bool = False) -> set:
    """1 - specificity and sensitivity at each cut, the slow way."""
    out = {(0.0, 0.0)}
    for cut in score.unique():
        hit = score <= cut if low else score >= cut
        out.add((round(hit[~yes].mean(), 9), round(hit[yes].mean(), 9)))
    return out


@pytest.mark.parametrize("low", [False, True])
def test_every_cut_is_a_count(low: bool) -> None:
    data = LABS.assign(value=-LABS["value"]) if low else LABS
    plot = ts.plot.roc(
        data, "value", event=MALE, id="id", event_when="low" if low else "high"
    )
    known = data.dropna(subset="value")
    want = counted(known["value"], known["sex"] == "M", low)
    assert {tuple(np.round(v, 9)) for v in curve(plot.axes).tolist()} == want
    one = plot.numbers.iloc[5]
    hit = known["value"] <= one["cut"] if low else known["value"] >= one["cut"]
    assert one["sensitivity"] == pytest.approx(hit[known["sex"] == "M"].mean())
    check_readable(plot)


def test_two_scores_as_r() -> None:
    plot = ts.plot.roc(LABS, ["start", "value"], event=MALE, id="id")
    seen = words(plot.figure)
    for name in ("start", "value"):
        area, low, high = (R[f"roc {name}", k] for k in ("area", "low", "high"))
        at = seen.index(name)
        assert seen[at + 1 : at + 4] == [
            str(len(BOTH)),
            str((BOTH["sex"] == "M").sum()),
            f"{area:.2f} ({low:.2f}, {high:.2f})",
        ]
        have = plot.numbers.query("curve == @name").iloc[0]
        np.testing.assert_allclose(
            have[["area", "area_low", "area_high"]].astype(float), [area, low, high]
        )
    parts = [R["roc difference", k] for k in ("estimate", "low", "high", "p")]
    text = "{:.2f} (95% CI {:.2f}, {:.2f}), p = {:.3f}".format(*parts)
    assert text in " ".join(plot.notes).replace("\N{MINUS SIGN}", "-")
    check_readable(plot)


def test_best_cut() -> None:
    plot = ts.plot.roc(BOTH, "value", event=MALE, id="id", best_cut=True)
    yes = BOTH["sex"] == "M"
    index = {
        cut: (BOTH["value"] >= cut)[yes].mean() - (BOTH["value"] >= cut)[~yes].mean()
        for cut in BOTH["value"].unique()
    }
    cut = max(index, key=index.__getitem__)
    hit = BOTH["value"] >= cut
    np.testing.assert_allclose(points(plot.axes), [[hit[~yes].mean(), hit[yes].mean()]])
    seen = words(plot.figure)
    assert f"\N{GREATER-THAN OR EQUAL TO} {cut:g}" in seen
    assert f"{hit[yes].mean():.2f}" in seen and f"{(~hit)[~yes].mean():.2f}" in seen


def test_groups_and_panels() -> None:
    plot = ts.plot.roc(BOTH, "value", event=MALE, id="id", by="group", total=True)
    names = [*sorted(BOTH["group"].unique()), "Total"]
    for i, name in enumerate(names):
        one = BOTH if name == "Total" else BOTH[BOTH["group"] == name]
        want = counted(one["value"], one["sex"] == "M")
        have = {tuple(np.round(v, 9)) for v in curve(plot.axes, i).tolist()}
        assert have == want
    plot = ts.plot.roc(BOTH, "value", event=MALE, id="id", panels="group")
    for ax, name in zip(plot.axes, names[:3], strict=True):
        one = BOTH[BOTH["group"] == name]
        head = ax.get_title(loc="left").split("\n")
        events = (one["sex"] == "M").sum()
        assert head[:2] == [name, f"n = {len(one)}, events = {events}"]
    check_readable(plot)


def test_who_is_missing() -> None:
    data = pd.DataFrame(
        {"s": [1, 2, None, 4, 5, 6], "e": ["Y", "N", "Y", "Y", None, "Y"]}
    )
    plot = ts.plot.roc(data, "s", event={"e": "Y"})
    assert plot.notes[0] == (
        "2 of 6 subjects are not shown: 1 with missing s, 1 with missing "
        "event status."
    )
    with pytest.warns(SummaryWarning, match="below 0.5"):
        ts.plot.roc(data.assign(s=-data["s"]), "s", event={"e": "Y"})


def test_perfect_score_has_no_interval() -> None:
    data = pd.DataFrame({"s": range(10), "e": ["N"] * 5 + ["Y"] * 5})
    plot = ts.plot.roc(data, "s", event={"e": "Y"})
    assert "1.00 (NE)" in words(plot.figure)


@pytest.mark.parametrize("n", [1, 2, 3, 500])
@pytest.mark.parametrize("groups", [1, 8])
def test_odd_numbers_of_subjects(n: int, groups: int) -> None:
    data = made(n, groups)
    data["e"] = np.where(data["y"] + 20 * np.sin(data["id"]) > 25, "Y", "N")
    data.loc[0, "e"] = "Y"
    plot = ts.plot.roc(data, "y", event={"e": "Y"}, by="arm", best_cut=True)
    check_readable(plot)


def test_long_names() -> None:
    data = made(40).assign(arm=lambda d: d["arm"] + " " + LONG)
    data["e"] = data["x"] > 25
    for more in ({"by": "arm"}, {"panels": "arm"}):
        plot = ts.plot.roc(data, "y", event={"e": True}, best_cut=True, **more)
        check_readable(plot)


def test_errors_say_what_to_write() -> None:
    data = made(6)
    with pytest.raises(InputError, match="event= says who has the event"):
        ts.plot.roc(data, "y")
    with pytest.raises(InputError, match="different columns with scores"):
        ts.plot.roc(data, ["y", "y"], event={"arm": "Group 1"})
    with pytest.raises(InputError, match="has several rows"):
        twice = pd.concat([data, data])
        ts.plot.roc(twice, "x", event={"arm": "Group 1"}, id="id")
    with pytest.raises(InputError, match=r"never holds 'dead'\. It holds 'Group 1'"):
        ts.plot.roc(data, "x", event={"arm": "dead"})
    with pytest.raises(InputError, match=r"by= needs one score.*panels='arm'"):
        ts.plot.roc(data, ["x", "y"], event={"x": ">30"}, by="arm")


def test_a_single_score_has_its_name_in_the_figure() -> None:
    data = made(40)
    ask = {"event": {"x": ">30"}, "labels": {"y": "Tumor marker", "arm": "Arm"}}
    seen = words(ts.plot.roc(data, "y", **ask).figure)
    assert {"Score", "Tumor marker"} <= set(seen) and "All subjects" not in seen
    assert "Tumor marker by arm" in words(
        ts.plot.roc(data, "y", by="arm", **ask).figure
    )
    assert "Tumor marker" in words(ts.plot.roc(data, "y", panels="arm", **ask).figure)
    plot = ts.plot.roc(data, "y", panels="arm", by="arm", **ask)
    assert "Score: Tumor marker." in plot.notes
