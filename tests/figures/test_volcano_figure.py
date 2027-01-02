"""Volcano: the points against R, and names that cover nothing."""

from __future__ import annotations

from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from scipy import stats

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import _layout
from tabsummary.plot._colors import INK
from tabsummary.plot._measure import plain

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
TWO = ["Placebo", "High dose"]


def data(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def from_r(group, term, stat):
    return r_numbers()["effects", group, term, stat]


def draw(events=None, column="term", groups=TWO, **more):
    more = {"reference": "Placebo", "subject_data": data("people"), **more}
    levels = {"group": groups, **more.pop("levels", {})} if groups else None
    return ts.plot.volcano(
        data("effects") if events is None else events, column, id="id", by="group",
        levels=levels, **more,
    )  # fmt: skip


def symbols(plot, panel=0):
    """By event and group: the place in points, the value, the p-value, the look."""
    area, looks, out = plot._layout_of().plots[panel], plot._looks(), {}
    for m in (m for m in area.marks if m.part == "points"):
        look = looks.look("points", m.group, own=m.own)
        at = zip(*area.at(m.x, m.y), m.x, m.y, m.texts, strict=True)
        for x, y, value, p, tip in at:
            events = tip.partition(f": {m.group} ")[0]
            for event in events.split("; "):
                out[event, m.group] = (float(x), float(y)), value, p, look["marker"]
    return out


def lines_of(plot):
    page = plot._layout_of()
    return [s for s in page.strokes if s.part == "reflines"], page.plots


def named(plot):
    """The names beside the points; one of several lines is one name."""
    return " ".join(t for t in texts(plot._layout_of(), "data_labels"))


def small(rows, size=8):
    people = pd.DataFrame({"id": range(size), "arm": ["A", "B"] * (size // 2)})
    events = pd.DataFrame(rows, columns=["id", "term"])
    return events, {"id": "id", "by": "arm", "subject_data": people, "reference": "A"}


# ---- the numbers


def test_points_are_the_numbers_of_r():
    here = symbols(draw())
    assert len(here) == 186
    for (event, group), (_, x, p, _) in here.items():
        assert group == "High dose"
        if x == pytest.approx(0, abs=1e-12):
            continue
        assert x == pytest.approx(from_r(group, event, "difference"))
        assert p == pytest.approx(from_r(group, event, "p"))


def test_numbers_and_results_hold_what_r_calculates():
    plot = draw(measure="risk ratio", at_least="5%")
    rows = plot.numbers[lambda d: d["estimate"].gt(0) & np.isfinite(d["estimate"])]
    assert len(rows) > 10
    for row in rows.itertuples():
        key = row.group, row.name
        assert row.n == from_r(*key, "n")
        assert row.percent == pytest.approx(from_r(*key, "percent"))
        assert row.estimate == pytest.approx(from_r(*key, "risk ratio"))
        assert row.p_value == pytest.approx(from_r(*key, "p"))
    found = plot.results.set_index(["name", "group", "statistic"])
    row = found.loc["PRURITUS", "High dose", "p-value"]
    assert row["value"] == pytest.approx(from_r("High dose", "PRURITUS", "p"))
    assert row["text"] == "<0.001" and row["versus"] == "Placebo"
    assert row["method"] == "Fisher exact test"
    assert found.loc["PRURITUS", "High dose", "risk ratio"]["versus"] == "Placebo"
    assert {*plot.results["statistic"]} == {
        "n",
        "N",
        "percent",
        "risk ratio",
        "p-value",
    }


def test_odds_ratios_are_the_ones_of_r():
    found = draw(measure="odds ratio", at_least="5%").numbers
    found = found[found["estimate"].gt(0) & np.isfinite(found["estimate"])]
    assert len(found) > 10
    for row in found.itertuples():
        want = from_r(row.group, row.name, "odds ratio")
        assert row.estimate == pytest.approx(want)


def test_chi_square_is_the_one_of_scipy():
    plot = draw(tests="chi-square", at_least="5%")
    found = plot.numbers.dropna(subset=["p_value"])
    size = data("people")["group"].value_counts()
    placebo = plot.numbers[plot.numbers["group"] == "Placebo"].set_index("name")["n"]
    few = 0
    for row in found.itertuples():
        a, b = row.n, placebo[row.name]
        table = [[a, size["High dose"] - a], [b, size["Placebo"] - b]]
        want = stats.chi2_contingency(table, correction=False)
        assert row.p_value == pytest.approx(want.pvalue)
        few += (want.expected_freq < 5).any()
    assert few > 1
    notes = " ".join(plot.notes)
    assert "Pearson chi-square test, two-sided" in notes
    assert f"{few} comparisons with an expected count below 5" in notes


def test_the_same_with_polars_and_from_subject_data():
    want = draw().numbers
    people = ts.subject_data(data("people"), id="id", by="group", levels={"group": TWO})
    other = people.plot.volcano(data("effects"), "term", reference="Placebo").numbers
    pd.testing.assert_frame_equal(want, other)
    events = pl.from_pandas(data("effects"))
    some = draw(events, subject_data=pl.from_pandas(data("people"))).numbers
    assert isinstance(some, pl.DataFrame)
    found = [v for v in some["p_value"].to_list() if v is not None and v == v]
    assert found == pytest.approx(want["p_value"].dropna().tolist())


# ---- the axes and the lines


def test_small_p_values_stand_on_top():
    plot = draw()
    lines, (area,) = lines_of(plot)
    assert area.y.scale.log and area.y.scale.reverse
    assert {"0.0001", "0.001", "0.01", "0.1", "1"} <= {
        *texts(plot._layout_of(), "tick_labels")
    }
    page = plot._layout_of()
    assert "p-value" in texts(page, "axis_labels")
    assert "Difference to Placebo (percentage points)" in texts(page, "axis_labels")
    assert "p = 0.05" in texts(page, "reflines")
    null, level = lines
    assert null.x == null.x2 == pytest.approx(float(area.at(0, 1)[0]))
    assert null.look["color"] == INK and null.look["linestyle"] == "solid"
    assert level.y == level.y2 == pytest.approx(float(area.at(0, 0.05)[1]))
    assert level.look["linestyle"] == "dashed"
    here = symbols(plot)
    assert here["PRURITUS", "High dose"][0][1] > here["DIZZINESS", "High dose"][0][1]


def test_a_linear_axis_goes_from_0_to_1():
    area = draw().y_axis(scale="linear")._layout_of().plots[0]
    assert not area.y.scale.log and area.y.scale.reverse
    assert area.y.places[0] == 0 and area.y.places[-1] == 1


def test_the_line_of_a_ratio_is_at_1():
    plot = draw(measure="risk ratio")
    lines, (area,) = lines_of(plot)
    assert lines[0].x == pytest.approx(float(area.at(1, 1)[0]))
    assert "Risk ratio, High dose / Placebo" in texts(plot._layout_of(), "axis_labels")


def test_p_line():
    plot = draw(p_line=0.01)
    assert "p = 0.01" in texts(plot._layout_of(), "reflines")
    assert any("Filled symbol = p <0.01." in n for n in plot.notes)
    full = {e for (e, _), v in symbols(plot).items() if "open" not in v[3]}
    rows = plot.numbers
    assert full == set(rows.loc[rows["p_value"] < 0.01, "name"])
    none = draw(p_line=None)
    assert texts(none._layout_of(), "reflines") == []
    assert not any("Filled symbol" in t for t in none.notes)
    assert not any("open" in v[3] for v in symbols(none).values())
    comma = draw().formats(decimal_mark=",")
    assert "p = 0,05" in texts(comma._layout_of(), "reflines")
    for wrong in (5, 0, True, "0.05"):
        with pytest.raises(InputError, match="p_line=: write a p-value such as"):
            draw(p_line=wrong)


def test_another_symbol_keeps_the_meaning_of_filled_and_open():
    for plot in (draw().group("High dose", marker="diamond"),
                 draw().points(marker="diamond")):  # fmt: skip
        found = symbols(plot)
        assert {v[3] for v in found.values()} == {"D", "open D"}
        assert any("Filled symbol" in n for n in plot.notes)


def test_very_small_p_values():
    events, said = small([(i, "Rash") for i in range(1, 200, 2)], 200)
    plot = ts.plot.volcano(events, "term", **said)
    page = plot._layout_of()
    places = page.plots[0].y.places
    assert 3 <= len(places) <= 9 and faults(page) == []
    marks = [t for t in texts(page, "tick_labels") if t.startswith("10-")]
    assert len(marks) >= len(places) - 1  # and 1 itself
    assert "1e-" not in " ".join(texts(page))
    plain = plot.y_axis(format=".0e")._layout_of()
    assert any("e" in t for t in texts(plain, "tick_labels"))


def test_ratio_with_nobody_in_one_group():
    plot = draw(measure="risk ratio")
    (area,) = plot._layout_of().plots
    n = plot.numbers.pivot(index="name", columns="group", values="n")
    seen = 0
    for (event, _), ((x, _), value, _, sign) in symbols(plot).items():
        a, b = n.loc[event, "High dose"], n.loc[event, "Placebo"]
        if a and b:
            assert sign.removeprefix("open ") == "s"
            assert value == pytest.approx(from_r("High dose", event, "risk ratio"))
        else:
            assert sign.removeprefix("open ") == (">" if a else "<")
            end = area.left + area.wide if a else area.left
            assert x == pytest.approx(end)
            seen += 1
    assert seen > 50
    note = "event in only one of the two groups, so there is no ratio."
    assert any(note in t for t in plot.notes)
    assert not any(note in t for t in draw().notes)


# ---- the names


def test_the_smallest_p_values_have_a_name():
    plot = draw(label_points=3)
    want = plot.numbers.nsmallest(3, "p_value")["name"]
    assert sorted(texts(plot._layout_of(), "data_labels")) == sorted(want)
    under = (plot.numbers["p_value"] < 0.05).sum()
    assert f"{under - 3} more events above the line not labeled." in plot.notes[-1]
    bare = plot.data_labels(visible=False)
    assert not any("not labeled" in n for n in bare.notes)


def test_one_name_for_events_at_one_place():
    plot = draw()
    assert "HYPERHIDROSIS; SINUS BRADYCARDIA" in named(plot)
    for name in plot.numbers.loc[plot.numbers["p_value"] < 0.05, "name"]:
        assert name in named(plot)
    assert not any("not shown for lack" in n for n in plot.notes)


def test_a_name_without_room_gets_the_first_choice(monkeypatch):
    plot = draw()
    monkeypatch.setattr(_layout, "TRIES", 1)
    assert "1 text not shown for lack of space." in plot.notes
    monkeypatch.undo()
    assert not any("not shown for lack" in n for n in draw().notes)


@pytest.mark.parametrize("width", ["18cm", 5, 10])
def test_a_name_stands_at_its_point_whatever_the_size(width):
    plot = draw().layout(width=width)
    page = plot._layout_of()
    assert faults(page) == []
    at = np.array(symbols(plot)["PRURITUS", "High dose"][0])
    (name,) = [t for t in page.texts if plain(t.line) == "PRURITUS"]
    low, high = name.corners.min(axis=0), name.corners.max(axis=0)
    assert np.hypot(*(at - np.clip(at, low, high))) < 12


def test_two_groups_at_one_place_give_one_name():
    people = pd.DataFrame({"id": range(90), "group": ["A", "B", "C"] * 30})
    ids = people.loc[people["group"] != "A", "id"]
    events = pd.DataFrame({"id": ids[: 2 * 15], "term": "Rash"})
    plot = draw(events, groups=None, subject_data=people, reference="A")
    assert texts(plot._layout_of(), "data_labels") == ["Rash"]
    assert "2 points at 1 position." in " ".join(plot.notes)
    one = plot.group("B", visible=False)
    assert texts(one._layout_of(), "data_labels") == ["Rash"]


def many_events():
    """Made-up patients with many events close to each other."""
    rng = np.random.default_rng(1)
    people = pd.DataFrame({"id": range(500), "group": ["A", "B"] * 250})
    rows = [
        (i, f"Event with a rather long name {k}")
        for k in range(60)
        for i in range(500)
        if rng.random() < 0.05 + 0.002 * k * (i % 2)
    ]
    return people, pd.DataFrame(rows, columns=["id", "term"])


@pytest.mark.parametrize("more", [{}, {"measure": "risk ratio"}, {"width": 3.6}])
def test_names_cover_nothing(more):
    people, events = many_events()
    wide = more.pop("width", None) if "width" in more else None
    plot = draw(
        events, groups=None, subject_data=people, reference="A", label_points=30, **more
    )
    plot = plot.layout(width=wide) if wide else plot
    page = plot._layout_of()
    assert faults(page) == []
    (area,) = page.plots
    spots = np.array([v[0] for v in symbols(plot).values()])
    found = [t for t in page.texts if t.part == "data_labels"]
    leads = [np.linspace((s.x, s.y), (s.x2, s.y2), 50)
             for s in page.strokes if s.part == "data_labels"]  # fmt: skip
    assert len(found) >= 5 and leads
    for t in found:
        low, high = t.corners.min(axis=0), t.corners.max(axis=0)
        assert (low >= (area.left - 1, area.bottom - 1)).all()
        assert high[0] <= area.left + area.wide + 1
        assert high[1] <= area.bottom + area.high + 1
        inside = ((spots > low - 1) & (spots < high + 1)).all(axis=1)
        assert not inside.any(), t
        for line in leads:
            on = ((line[1:-1] > low + 0.5) & (line[1:-1] < high - 0.5)).all(axis=1)
            assert not on.any(), t
    for line in leads:
        away = np.hypot(*(line[:, None] - spots[None]).transpose(2, 0, 1)).min(axis=0)
        assert (away < 3).sum() == 0, "a line goes through another symbol"
    # Every name that was asked for is there or counted.
    lost = [n for n in plot.notes if "not shown for lack of space" in n]
    lost = int(lost[0].split()[0]) if lost else 0
    shown = " ".join(texts(page, "data_labels")).count("Event")
    rows = plot.numbers[plot.numbers["p_value"] < 0.05].nsmallest(30, "p_value")
    places = len(rows.drop_duplicates(["estimate", "p_value"]))
    assert len(rows) == 30 and places <= shown + lost <= 30


def test_named_events():
    plot = draw(label_points=["DIARRHOEA", "PRURITUS"])
    assert {*texts(plot._layout_of(), "data_labels")} == {"DIARRHOEA", "PRURITUS"}
    assert named(draw(label_points="DIARRHOEA")) == "DIARRHOEA"
    assert named(draw(label_points=0)) == ""
    with pytest.raises(InputError, match=r"label_points=: 'PRURITIS' .* 'PRURITUS'"):
        draw(label_points=["PRURITIS"])
    for wrong in (-1, True, 2.5, [1]):
        with pytest.raises(InputError, match="label_points=: write how many"):
            draw(label_points=wrong)


# ---- groups and panels


def test_comparisons_without_the_event_are_counted():
    plot = draw(groups=ARMS)
    n = plot.numbers.pivot(index="name", columns="group", values="n")
    nobody = sum((n[g] + n["Placebo"] == 0).sum() for g in ARMS[1:])
    assert f"Not shown: {nobody} comparisons with no events." in plot.notes
    assert len(symbols(plot)) == 2 * len(n) - nobody
    assert f"{2 * len(n) - nobody} points at " in " ".join(plot.notes)
    legend = texts(plot._layout_of(), "legend")
    assert legend == ["Low dose (N = 96)", "High dose (N = 72)"]
    assert texts(draw()._layout_of(), "legend") == []


def test_a_group_keeps_its_color_without_the_others():
    def color(plot):
        (group,) = {m.group for m in plot._layout_of().plots[0].marks if
                    m.part == "points" and m.group == "High dose"}  # fmt: skip
        mark = next(m for m in plot._spec.panels[0].marks if m.group == group)
        return mark.own["color"]

    people = ts.subject_data(data("people"), id="id", by="group",
                             levels={"group": ARMS})  # fmt: skip
    every = people.plot.volcano(data("effects"), "term", reference="Placebo")
    some = people.plot.volcano(data("effects"), "term", reference="Placebo",
                               levels={"group": TWO})  # fmt: skip
    assert color(every) == color(some)


def test_groups_that_share_subjects_are_not_compared():
    plot = draw(groups=ARMS, total="All")
    assert "Not compared, because of common subjects: All and Placebo." in plot.notes
    assert {g for _, g in symbols(plot)} == {*ARMS[1:]}


def test_panels():
    events, people = data("effects"), data("people")
    plot = draw(panels="sex", at_least="5%")
    page = plot._layout_of()
    assert len(page.plots) == 2 and faults(page) == []
    found = plot.numbers.set_index(["panel", "name", "group"])
    for sex in ("F", "M"):
        ids = people.loc[
            (people["sex"] == sex) & (people["group"] == "High dose"), "id"
        ]
        row = found.loc[sex, "PRURITUS", "High dose"]
        count = events[events["id"].isin(ids) & (events["term"] == "PRURITUS")]["id"]
        assert row["n"] == count.nunique() and row["N"] == len(ids)


@pytest.mark.parametrize("groups", [2, 8, 12])
@pytest.mark.parametrize("size", [5, 12])
def test_many_groups_and_letters_of_other_sizes(groups, size):
    people = data("people")
    long = "Dose group with a long name number"
    people["group"] = [f"{long} {i % groups + 1}" for i in range(len(people))]
    events = data("effects").drop(columns="group")
    plot = draw(events, groups=None, subject_data=people, reference=f"{long} 1")
    plot = plot.font(fontsize=size)
    assert faults(plot._layout_of()) == []
    assert faults(plot.layout(width=3.5)._layout_of()) == []


# ---- nearly nothing, and errors


@pytest.mark.parametrize("rows", [0, 1])
@pytest.mark.parametrize("measure", ["difference", "risk ratio"])
def test_nearly_no_data(rows, measure):
    events = data("effects").query("group == 'High dose'").iloc[:rows]
    plot = draw(events, measure=measure)
    page = plot._layout_of()
    assert faults(page) == [] and len(symbols(plot)) == rows
    assert ("No values" in texts(page, "data_labels")) == (rows == 0)
    assert not any("adjusted" in t for t in plot.notes)


def test_an_event_of_all_subjects_is_counted_in_a_note():
    events, said = small([(i, "Rash") for i in range(8)])
    plot = ts.plot.volcano(events, "term", **said)
    note = "Not shown: 1 comparison where all subjects have the event."
    assert note in plot.notes and faults(plot._layout_of()) == []


def test_what_is_missing_is_an_error():
    with pytest.raises(InputError, match="the group that the others are compared with"):
        draw(reference=None)
    with pytest.raises(InputError, match="reference="):
        draw(reference="Nobody")
    with pytest.raises(InputError, match="no group can be compared"):
        draw(groups=["Placebo"])
    with pytest.raises(InputError, match="test"):
        draw(tests="t test")
    with pytest.raises(InputError, match="measure"):
        draw(measure="hazard ratio")


def test_alt_text_and_notes():
    plot = draw()
    assert plot.alt.startswith("Difference and p-value of 186 events")
    assert "High dose against Placebo, 158 subjects" in plot.alt
    assert "Each subject is counted once for each event." in plot.notes
    assert not any("row" in n for n in plot.notes)
