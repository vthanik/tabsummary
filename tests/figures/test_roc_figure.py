"""ROC curve: each cutoff counted in pandas, areas and intervals as in R."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

ROOT = Path(__file__).parents[2] / "validation"
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / f"{name}.csv")


R = {
    (r["test"], r["element"]): float(r["value"])
    for r in csv.DictReader(
        (ROOT / "expected" / "plot_points.csv").read_text().splitlines()
    )
}
LABS = read("plot_labs").query("test.str.startswith('Alanine') and week == 2")
LABS = LABS.assign(start=LABS["value"] - LABS["change"])
LABS = LABS.merge(read("plot_people")[["id", "sex"]], on="id")
BOTH = LABS.dropna(subset=["start", "value"])
MALE = {"sex": "M"}


def made(n: int, groups: int = 2, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = np.round(rng.lognormal(3.2, 0.4, n), 1)
    y = np.round(x * rng.lognormal(0.1, 0.35, n), 1)
    y[n // 2 : n // 2 + 1] = np.nan
    arm = [f"Group {i % groups + 1}" for i in range(n)]
    return pd.DataFrame({"id": np.arange(n), "arm": arm, "x": x, "y": y})


def marks(plot, part, panel=0, group=None):
    found = [m for m in plot._layout_of().plots[panel].marks if m.part == part]
    return [m for m in found if group in (None, m.group)]


def places(mark) -> set:
    return {
        (round(float(a), 9), round(float(b), 9))
        for a, b in zip(mark.x, mark.y, strict=True)
    }


def counted(score: pd.Series, yes: pd.Series, low: bool = False) -> set:
    """1 - specificity and sensitivity at each cutoff, the slow way."""
    out = {(0.0, 0.0)}
    for cut in score.unique():
        hit = score <= cut if low else score >= cut
        out.add((round(hit[~yes].mean(), 9), round(hit[yes].mean(), 9)))
    return out


def result(plot, statistic, group="All", panel="") -> pd.Series:
    rows = plot.results
    here = (rows["statistic"] == statistic) & (rows["group"] == group)
    (one,) = rows[here & (rows["panel"] == panel)].itertuples()
    return one


def said(plot, part="add_stats") -> str:
    return " ".join(texts(plot._layout_of(), part)).replace("\N{MINUS SIGN}", "-")


# ---- the curves


@pytest.mark.parametrize("low", [False, True])
def test_every_cutoff_is_a_count(low):
    data = LABS.assign(value=-LABS["value"]) if low else LABS
    plot = ts.plot.roc(
        data, "value", event=MALE, id="id", event_when="low" if low else "high"
    )
    known = data.dropna(subset="value")
    (line,) = marks(plot, "lines")
    assert places(line) == counted(known["value"], known["sex"] == "M", low)
    one = plot.numbers.iloc[5]
    hit = known["value"] <= one["cut"] if low else known["value"] >= one["cut"]
    assert one["sensitivity"] == pytest.approx(hit[known["sex"] == "M"].mean())
    assert one["specificity"] == pytest.approx(1 - hit[known["sex"] != "M"].mean())
    assert np.isnan(plot.numbers["cut"].iloc[0]), "nobody is positive there"
    assert ("Low scores indicate the event." in plot.notes) == low
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_two_scores_as_r(engine):
    data = LABS if engine == "pandas" else pl.from_pandas(LABS)
    plot = ts.plot.roc(data, ["start", "value"], event=MALE, id="id")
    assert type(plot.numbers).__module__.startswith(engine)
    if engine == "polars":
        return
    printed = said(plot)
    for name in ("start", "value"):
        area, low, high = (R[f"roc {name}", k] for k in ("area", "low", "high"))
        assert f"{area:.2f} ({low:.2f}, {high:.2f})" in printed
        for k, v in (("area", area), ("area ci low", low), ("area ci high", high)):
            assert result(plot, k, name).value == pytest.approx(v)
        assert result(plot, "n", name).value == len(BOTH)
        assert result(plot, "events", name).value == (BOTH["sex"] == "M").sum()
    parts = [R["roc difference", k] for k in ("estimate", "low", "high", "p")]
    assert "{:.2f} ({:.2f}, {:.2f}), p = {:.3f}".format(*parts) in printed
    row = result(plot, "difference", "start")
    assert (row.versus, row.method) == ("value", "DeLong")
    assert row.value == pytest.approx(parts[0])
    assert result(plot, "p-value", "start").value == pytest.approx(parts[3])
    note = "Difference = area of start minus area of value. p-value: DeLong test."
    assert note in plot.notes
    assert note not in plot.add_stats("area").notes, "nobody sees a difference then"
    assert faults(plot._layout_of()) == []


def test_two_scores_are_compared_in_each_panel():
    """It was left out as soon as there were panels."""
    both = ["start", "value"]
    plot = ts.plot.roc(BOTH, both, event=MALE, id="id", panels="group")
    for name in ("Placebo", "High dose"):
        own = BOTH[BOTH["group"] == name]
        found = ts.stat.compare_roc(own["sex"] == "M", own["start"], own["value"])
        row = result(plot, "difference", "start", name)
        assert row.value == pytest.approx(found.estimate)
        assert result(plot, "p-value", "start", name).value == pytest.approx(
            found.p_value
        )
    assert said(plot).count("Difference (95% CI)") == 3
    assert faults(plot._layout_of()) == []


def test_three_scores_have_no_test():
    data = BOTH.assign(third=lambda d: d["value"] + d["start"])
    plot = ts.plot.roc(data, ["start", "value", "third"], event=MALE)
    assert "difference" not in set(plot.results["statistic"])
    with pytest.raises(InputError, match="'difference' needs two scores"):
        plot.add_stats("difference")


def test_the_best_cutoff():
    plot = ts.plot.roc(BOTH, "value", event=MALE, id="id", youden=True)
    yes = BOTH["sex"] == "M"
    index = {
        cut: (BOTH["value"] >= cut)[yes].mean() - (BOTH["value"] >= cut)[~yes].mean()
        for cut in BOTH["value"].unique()
    }
    cut = max(index, key=index.__getitem__)
    hit = BOTH["value"] >= cut
    (point,) = marks(plot, "points")
    assert places(point) == {(round(hit[~yes].mean(), 9), round(hit[yes].mean(), 9))}
    printed = said(plot)
    assert f"\N{GREATER-THAN OR EQUAL TO} {cut:g}" in printed
    assert f"{hit[yes].mean():.2f} {(~hit)[~yes].mean():.2f}" in printed
    assert result(plot, "best cutoff").value == cut
    assert "Youden index" in " ".join(plot.notes)
    assert "Youden index" not in " ".join(plot.points(visible=False).notes)


@pytest.mark.filterwarnings("ignore:.*the area of")
def test_a_low_score_keeps_its_sign_in_the_best_cutoff():
    plot = ts.plot.roc(BOTH, "value", event=MALE, youden=True, event_when="low")
    row = result(plot, "best cutoff")
    assert row.value > 0 and row.text == f"\N{LESS-THAN OR EQUAL TO} {row.value:g}"


def test_groups_and_panels():
    plot = ts.plot.roc(BOTH, "value", event=MALE, id="id", by="group", total=True)
    for name in [*BOTH["group"].unique(), "Total"]:
        one = BOTH if name == "Total" else BOTH[BOTH["group"] == name]
        (line,) = marks(plot, "lines", group=name)
        assert places(line) == counted(one["value"], one["sex"] == "M")
        assert result(plot, "n", name).value == len(one)
    plot = ts.plot.roc(BOTH, "value", event=MALE, id="id", panels="group")
    for i, plotted in enumerate(plot._layout_of().plots):
        one = BOTH[BOTH["group"] == plotted.panel.name]
        (line,) = marks(plot, "lines", i)
        assert places(line) == counted(one["value"], one["sex"] == "M")
        events = result(plot, "events", panel=plotted.panel.name)
        assert events.value == (one["sex"] == "M").sum()
    assert faults(plot._layout_of()) == []


def test_a_group_can_contain_others():
    arms = ["Placebo", "Low dose", "High dose"]
    levels = {"group": and_joined(arms, "Any dose", arms[1:])}
    plot = ts.plot.roc(BOTH, "value", event=MALE, by="group", levels=levels)
    want = (BOTH["group"] != "Placebo").sum()
    assert result(plot, "n", "Any dose").value == want


# ---- how it looks


def test_the_plot_is_a_square_from_0_to_1_with_the_line_of_chance():
    (p,) = ts.plot.roc(BOTH, "value", event=MALE)._layout_of().plots
    assert p.wide == pytest.approx(p.high, abs=1)
    for side in (p.x, p.y):
        assert (side.scale.low, side.scale.high) == (0, 1)
        assert side.texts == ["0.0", "0.2", "0.4", "0.6", "0.8", "1.0"]
    (line,) = [m for m in p.marks if m.part == "reflines"]
    assert places(line) == {(0, 0), (1, 1)}
    plot = ts.plot.roc(BOTH, "value", event=MALE)
    assert "Dashed line = chance." in plot.notes
    assert "Dashed line = chance." not in plot.reflines(visible=False).notes


def test_a_note_explains_only_what_is_printed():
    plot = ts.plot.roc(BOTH, "value", event=MALE)
    delong = "CI for the area: DeLong."
    for one in (plot, plot.add_stats("area"), plot.add_stats("n", "area")):
        assert delong in one.notes
    for one in (plot.add_stats("n"), plot.add_stats(visible=False)):
        assert delong not in one.notes


def test_the_statistics_in_the_order_and_the_words_of_the_user():
    plot = ts.plot.roc(BOTH, "value", event=MALE, by="group", youden=True)
    page = plot.add_stats({"area": "AUC"}, "n")._layout_of()
    heads = [t for t in texts(page, "add_stats") if t in ("AUC", "n", "Events")]
    assert heads == ["AUC", "n"]
    page = plot.add_stats("area", loc="lower right")._layout_of()
    assert faults(page) == []


@pytest.mark.parametrize(
    ("word", "match"),
    [
        ("aera", "Did you mean 'area'"), ("best_cutoff", "Did you mean 'best cutoff'"),
        ("event", "Did you mean 'events'"),
    ],
)  # fmt: skip
def test_a_wrong_statistic(word, match):
    plot = ts.plot.roc(BOTH, "value", event=MALE, youden=True)
    with pytest.raises(InputError, match=match):
        plot.add_stats(word)


def test_a_part_that_was_not_calculated():
    plot = ts.plot.roc(BOTH, "value", event=MALE)
    with pytest.raises(InputError, match=r"'best cutoff' needs youden=True"):
        plot.add_stats("best cutoff")
    with pytest.raises(InputError, match=r"points\(\): no cutoff was selected"):
        plot.points(marker="s")


def test_a_single_score_has_its_name_in_the_figure():
    data = made(40)
    ask = {"event": {"x": ">30"}, "labels": {"y": "Tumor marker", "arm": "Arm"}}
    for more in ({}, {"by": "arm"}, {"panels": "arm"}, {"by": "arm", "panels": "arm"}):
        plot = ts.plot.roc(data, "y", **ask, **more)
        assert "Score: Tumor marker." in plot.notes
        assert "All" not in texts(plot._layout_of())
        assert faults(plot._layout_of()) == []
    assert "Arm" in texts(ts.plot.roc(data, "y", by="arm", **ask)._layout_of())


def test_two_scores_with_the_same_label():
    same = {"x": "Marker", "y": "Marker"}
    data = made(40).assign(ill=lambda d: d["x"] > 25)
    plot = ts.plot.roc(data, ["x", "y"], event={"ill": True}, labels=same)
    assert set(plot.numbers["group"]) == {"x", "y"}


def test_groups_differ_without_color_and_keep_their_look():
    data = made(90, groups=3)
    ask = {"event": {"x": ">25"}, "by": "arm", "youden": True}
    every = {m.group: m.own for m in marks(ts.plot.roc(data, "y", **ask), "points")}
    assert len({own["marker"] for own in every.values()}) == 3
    some = ts.plot.roc(data, "y", where={"arm": ["Group 1", "Group 3"]}, **ask)
    for m in marks(some, "points"):
        assert m.own == every[m.group]


# ---- the subjects


def test_who_is_missing():
    data = pd.DataFrame(
        {"s": [1, 2, None, 4, 5, 6], "e": ["Y", "N", "Y", "Y", None, "Y"]}
    )
    plot = ts.plot.roc(data, "s", event={"e": "Y"})
    assert plot.notes[0] == (
        "2 of 6 subjects are not shown: 1 with missing s, 1 with missing event status."
    )
    with pytest.warns(SummaryWarning, match='below 0.5.*event_when="low"'):
        ts.plot.roc(data.assign(s=-data["s"]), "s", event={"e": "Y"})


def test_a_perfect_score_has_no_interval():
    data = pd.DataFrame({"s": range(10), "e": ["N"] * 5 + ["Y"] * 5})
    plot = ts.plot.roc(data, "s", event={"e": "Y"})
    assert "1.00 (NE)" in said(plot)


def test_a_group_without_events_is_not_estimable():
    data = BOTH.assign(ill=(BOTH["sex"] == "M") & (BOTH["group"] == "Placebo"))
    plot = ts.plot.roc(data, "value", event={"ill": True}, by="group", youden=True)
    for word in ("area", "best cutoff", "sensitivity"):
        row = result(plot, word, "Low dose")
        assert row.text == "NE" and np.isnan(row.value)
    assert not marks(plot, "lines", group="Low dose")
    assert "NE = not estimable" in " ".join(plot.notes)


def test_subjects_that_were_said_once():
    people = ts.subject_data(read("plot_people"), id="id", by="group")
    plot = people.plot.roc(LABS, "value", event=MALE)
    assert set(plot.results["group"]) == set(BOTH["group"])
    with pytest.raises(InputError, match=r"by= needs one score.*panels='group'"):
        people.plot.roc(LABS, ["start", "value"], event=MALE)


# ---- strange data


@pytest.mark.filterwarnings("ignore:.*the area of")
@pytest.mark.parametrize("n", [1, 2, 3, 500])
@pytest.mark.parametrize("groups", [1, 8, 12])
def test_odd_numbers_of_subjects(n, groups):
    data = made(n, groups)
    data["e"] = np.where(data["y"] + 20 * np.sin(data["id"]) > 25, "Y", "N")
    data.loc[0, "e"] = "Y"
    plot = ts.plot.roc(data, "y", event={"e": "Y"}, by="arm", youden=True)
    assert faults(plot._layout_of()) == []


def test_nobody_with_a_score_gives_a_figure_that_says_so():
    data = pd.DataFrame({"s": [np.nan, np.nan], "e": ["Y", "N"]})
    page = ts.plot.roc(data, "s", event={"e": "Y"})._layout_of()
    assert "No values" in texts(page) and faults(page) == []


@pytest.mark.parametrize("more", [{"by": "arm"}, {"panels": "arm"}])
@pytest.mark.parametrize(
    "size", [{}, {"width": 3.5}, {"fontsize": 5}, {"fontsize": 12, "width": 3.5}]
)
def test_long_names(more, size):
    data = made(40).assign(arm=lambda d: d["arm"] + " " + LONG)
    data["e"] = data["x"] > 25
    # Six statistics have no room on 3.5 inches. The error then names the width.
    best = "width" not in size
    plot = ts.plot.roc(data, "y", event={"e": True}, youden=best, **more)
    if "fontsize" in size:
        plot = plot.font(fontsize=size["fontsize"])
    if "width" in size:
        plot = plot.layout(width=size["width"])
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize(
    ("ask", "match"),
    [
        (lambda d: ts.plot.roc(d, "y"), "event= says who has the event"),
        (
            lambda d: ts.plot.roc(d, ["y", "y"], event={"arm": "Group 1"}),
            "different variables with scores",
        ),
        (
            lambda d: ts.plot.roc(
                pd.concat([d, d]), "x", event={"arm": "Group 1"}, id="id"
            ),
            "has several rows",
        ),
        (
            lambda d: ts.plot.roc(d, "x", event={"arm": "dead"}),
            r"never holds 'dead'\. It holds 'Group 1'",
        ),
        (
            lambda d: ts.plot.roc(d, ["x", "y"], event={"x": ">30"}, by="arm"),
            r"by= needs one score.*panels='arm'",
        ),
        (
            lambda d: ts.plot.roc(d, "x", event={"y": ">30"}, event_when="below"),
            "'high', 'low'",
        ),
        (lambda d: ts.plot.roc(d, "arm", event={"y": ">30"}), "must be numeric"),
        (lambda d: ts.plot.roc(d, event={"y": ">30"}), "name a variable with score"),
    ],
)
def test_errors_say_what_to_write(ask, match):
    with pytest.raises(InputError, match=match):
        ask(made(6))


def test_a_column_of_dates_is_no_score():
    data = made(6).assign(day=pd.date_range("2026-01-01", periods=6))
    with pytest.raises(InputError, match="it holds dates"):
        ts.plot.roc(data, "day", event={"arm": "Group 1"})
