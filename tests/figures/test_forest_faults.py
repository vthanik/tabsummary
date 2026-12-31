"""Forest plot: faults that were found when its page was written, and rows by name."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROWS = pd.DataFrame(
    {
        "part": ["", "Sex", "Sex", "Smoker", "Smoker", "Diabetes", "Diabetes"],
        "name": ["All patients", "Women", "Men", "Yes", "No", "Yes", "No"],
        "hr": [0.71, 0.65, 0.78, 0.7, 0.75, 0.8, 0.6],
        "low": [0.55, 0.45, 0.55, 0.5, 0.6, 0.5, 0.4],
        "high": [0.92, 0.94, 1.1, 0.98, 0.99, 1.2, 0.9],
    }
)
rng = np.random.default_rng(5)
PEOPLE = pd.DataFrame(
    {
        "arm": ["Placebo", "Drug", "High"] * 70,
        "sex": rng.choice(["Women", "Men"], 210),
        "days": rng.exponential(300, 210).round() + 1,
        "died": rng.integers(0, 2, 210),
    }
)


def draw(data=ROWS, **more):
    said = {"label": "name", "estimate": "hr", "low": "low", "high": "high",
            "heading": "part", "measure": "Hazard ratio"}  # fmt: skip
    return ts.plot.forest(data, **{**said, **more})


def heights(page):
    """By text beside the plot: its place from the bottom of the page."""
    found = {"".join(r.text for r in t.line): t for t in page.texts}
    return {k: t.y + 0.36 * t.font.size for k, t in found.items()}


# ---- p-values of a table


def compared(arms):
    people = PEOPLE[PEOPLE["arm"].isin(arms)]
    table = ts.survival(people, time="days", event={"died": 1}, by="arm")
    return table.compare("Placebo")


@pytest.mark.parametrize("interaction", [False, True])
def test_the_p_value_of_each_subgroup_is_shown(interaction):
    table = compared(["Placebo", "Drug"]).p_values()
    table = table.subgroups("sex", interaction=interaction)
    plot = table.plot()
    said = texts(plot._layout_of(), "text_columns")
    assert "p" in said
    for row in ("All subjects", "Women", "Men"):
        assert table.cell(row, "p, Drug and Placebo") in said
    assert ("interaction" in " ".join(said)) == interaction
    only = plot.text_columns("p")._layout_of()
    assert table.cell("Women", "p, Drug and Placebo") in texts(only, "text_columns")


def test_the_p_for_interaction_has_one_name_with_and_without_the_other_p():
    one = compared(["Placebo", "Drug"])
    for table in (one, one.p_values()):
        plot = table.subgroups("sex", interaction=True).plot()
        page = plot.text_columns("estimate", "p for interaction")._layout_of()
        assert "interaction" in " ".join(texts(page, "text_columns"))
        assert "p" not in texts(page, "text_columns")


def test_each_comparison_has_its_own_p_values():
    table = compared(["Placebo", "Drug", "High"]).p_values()
    found = table.subgroups("sex", interaction=True)
    want = {c.key: [r.cells.get(c.key, "") for r in found._board.rows]
            for c in found._board.columns if c.role == "p"}  # fmt: skip
    plot = found.plot()
    page = plot.layout(width=11)._layout_of()
    said = texts(page, "text_columns")
    for cells in want.values():
        for text in filter(None, cells):
            assert said.count(text) >= sum(v.count(text) for v in want.values())


# ---- a real minus


def test_a_negative_number_has_the_minus_of_the_axis():
    down = ROWS.assign(hr=-ROWS["hr"], low=-ROWS["high"], high=-ROWS["low"], n=-3,
                       code="A-1", date="2024-01-31")  # fmt: skip
    plot = draw(down, measure="Difference", columns=["n", "code", "date"])
    page = plot._layout_of()
    said = texts(page)
    assert "\N{MINUS SIGN}0.65 (\N{MINUS SIGN}0.94, \N{MINUS SIGN}0.45)" in said
    assert {"\N{MINUS SIGN}3", "A-1", "2024-01-31"} <= {*said}
    assert not [t for t in said if t.startswith("-")]
    comma = texts(plot.texts(decimal_mark=",")._layout_of())
    assert "\N{MINUS SIGN}0,65 (\N{MINUS SIGN}0,94; \N{MINUS SIGN}0,45)" in comma


def test_a_minus_is_found_by_the_one_of_the_keyboard():
    down = ROWS.assign(hr=-ROWS["hr"], low=-ROWS["high"], high=-ROWS["low"])
    plot = draw(down, measure="Difference").x_axis(ticks=[-1, 0])
    said = texts(
        plot.texts({"-1": "Less", "-0.65 (-0.94, -0.45)": "Mine"})._layout_of()
    )
    assert {"Less", "Mine"} <= {*said}


# ---- rows by name


def test_a_row_is_a_place_by_its_name():
    plot = draw().add_text("see note", x=0.5, y="Men")
    page = plot._layout_of()
    at = heights(page)
    assert at["see note"] == pytest.approx(at["Men"], abs=1.5)
    twice = draw().add_text("here", x=0.45, y="Diabetes, Yes")._layout_of()
    first, second = (
        t.y for t in twice.texts if "".join(r.text for r in t.line) == "Yes"
    )
    assert heights(twice)["here"] == pytest.approx(min(first, second) + 2.9, abs=1.5)
    with pytest.raises(InputError, match="'Diabetes, Yes'"):
        draw().add_text("here", x=0.45, y="Yes")


@pytest.mark.parametrize("long", ["Women", "Women " * 20])
def test_shading_covers_whole_rows_also_below_a_long_name(long):
    data = ROWS.replace({"name": {"Women": long.strip()}})
    plot = draw(data).add_shading(y=("Smoker, Yes", "Smoker, No"))
    page = plot._layout_of()
    (box,) = [b for b in page.boxes if b.part == "shading"]
    at = heights(page)
    rows = [t.y + 2.9 for t in page.texts
            if "".join(r.text for r in t.line) in ("Yes", "No")]  # fmt: skip
    inside = [y for y in rows if box.y < y < box.y + box.h]
    assert len(inside) == 2 and not box.y < at["Smoker"] < box.y + box.h
    assert not box.y < at["Diabetes"] < box.y + box.h
    one = draw(data).add_shading(y=("Men", "Men"))._layout_of()
    (box,) = [b for b in one.boxes if b.part == "shading"]
    assert box.h > 10 and box.y < heights(one)["Men"] < box.y + box.h
    assert faults(page) == []


# ---- an axis that is not there


def test_a_forest_plot_has_no_y_axis():
    plot = draw()
    assert "y_axis" not in dir(plot)
    with pytest.raises(InputError, match=r"a forest plot has no y axis"):
        plot.y_axis(label="x")
    for part in ("grid", "axis_lines", "axis_labels", "tick_labels"):
        with pytest.raises(InputError, match=r"a forest plot has no y axis"):
            getattr(plot, part)(axis="y")
        getattr(plot, part)(axis="x")
    plot.theme(ts.plot.Theme().grid(axis="y"))._layout_of()


def test_minor_ticks_of_ratios():
    page = draw().x_axis(minor_ticks=True)._layout_of()
    places = page.plots[0].x.small
    assert places and all(0.4 < v < 1.3 for v in places)
    assert any(v == pytest.approx(0.9) for v in places)
    change = draw(line=0).x_axis(ticks=[0.5, 0.6, 1])
    with pytest.raises(InputError, match=r'minor_ticks="every 1"'):
        change.x_axis(minor_ticks=True)


# ---- results


def test_a_p_value_that_cannot_be_calculated():
    """Nobody of one group had the event: the ratio has no interval and no p-value."""
    people = pd.DataFrame({"id": range(40), "arm": ["A", "B"] * 20})
    events = pd.DataFrame({"id": [1, 3, 5, 0, 1], "term": ["Rash"] * 3 + ["Ache"] * 2})
    study = ts.subject_data(people, id="id", by="arm")
    table = study.counts(events, "term").compare("A", measure="risk ratio (ci)")
    found = table.plot().results.set_index(["label", "statistic"])
    assert found.loc[("Ache", "risk ratio"), "value"] == 1
    assert np.isnan(found.loc[("Rash", "p"), "value"])
    assert found.loc[("Rash", "p"), "text"] in ("", "NE")


def test_every_p_value_of_the_table_is_in_the_results():
    """With a Wilcoxon test, the results had the p-value of the t-test."""
    rng = np.random.default_rng(5)
    data = pd.DataFrame(
        {
            "id": range(90), "arm": ["A", "B", "C"] * 30,
            "x": rng.lognormal(1, 1, 90), "ok": rng.choice(["yes", "no"], 90),
            "stage": np.repeat(["II", "III", "IV"], 30),
        }
    )  # fmt: skip
    people = ts.subject_data(data, id="id", by="arm")
    ok = people.summary("ok").compare("A").p_values()
    x = people.summary("x").compare("A").p_values("wilcoxon")
    for table in (ok, x.subgroups("stage", interaction=True)):
        want = [
            (r["group"], r["versus"], r["value"], r["text"], r["method"])
            for r in table._board.numbers
            if r["table"] in ("p_values", "interaction")
        ]
        found = table.plot().results.query("statistic.str.startswith('p')")
        names = ["group", "versus", "value", "text", "method"]
        assert len(want) > 1
        assert sorted(found[names].itertuples(index=False, name=None)) == sorted(want)


def test_the_p_value_in_the_results_is_the_printed_one():
    table = compared(["Placebo", "Drug"]).p_values().precision(p=".4f")
    table = table.subgroups("sex")
    plot = table.plot()
    found = plot.results.query("statistic == 'p' and label == 'Women'")
    assert found["text"].item() == table.cell("Women", "p, Drug and Placebo")
    assert found["text"].item() in texts(plot._layout_of())


# ---- the axis


def test_the_axis_names_both_groups_that_are_compared():
    """A difference said only "minus Placebo", minus from what?"""
    two = PEOPLE[PEOPLE["arm"] != "High"]
    table = ts.summary(two, "sex", by="arm").compare("Placebo", "difference")
    said = texts(table.plot()._layout_of(), "axis_labels")
    assert said == ["Difference (Drug minus Placebo)"]
    ratio = compared(["Placebo", "Drug"]).subgroups("sex").plot()._layout_of()
    assert texts(ratio, "axis_labels") == ["Hazard ratio (Drug / Placebo)"]


def test_ratios_of_zero_have_a_place_on_a_linear_axis():
    data = ROWS.assign(hr=[0, *ROWS["hr"][1:]], low=[0, *ROWS["low"][1:]])
    log = draw(data)._layout_of()
    assert [(m.group, way) for m, _, _, way in log.plots[0].arrows] == [
        ("All patients", -1)
    ]
    page = draw(data).x_axis(scale="linear")._layout_of()
    assert not page.plots[0].arrows and not page.notes
    assert page.plots[0].x.scale.low < 0
    assert draw().x_axis(scale="linear")._layout_of().plots[0].x.scale.low > 0


def test_the_axis_of_a_model_names_its_measure_once():
    births = PEOPLE.assign(young=PEOPLE["days"] < 200)
    table = ts.model(births, kind="logistic", event={"died": 1}, predictors="sex")
    assert texts(table.plot()._layout_of(), "axis_labels") == ["Odds ratio"]


def test_the_diamond_is_not_smaller_than_the_squares():
    """The painter evens out the symbols. The figure made the diamond smaller again."""
    page = draw(overall="All patients")._layout_of()
    sizes = {
        m.own["marker"]: m.own["markersize"]
        for m in page.plots[0].panel.marks
        if m.part == "points"
    }
    assert sizes["D"] == sizes["s"]


def test_the_heading_of_a_model_keeps_its_interval():
    births = PEOPLE.assign(young=PEOPLE["days"] < 200)
    table = ts.model(births, kind="logistic", event={"died": 1}, predictors="sex")
    said = texts(table.plot()._layout_of(), "text_columns")
    assert "(95% CI)" in " ".join(said)


def test_ne_in_a_subgroup_is_explained():
    people = PEOPLE[PEOPLE["arm"] != "High"]
    people = people.assign(site=["A", "B"] * 69 + ["C", "C"], died=[0, 1] * 70)
    people.loc[people["site"] == "C", "died"] = 0
    table = ts.survival(people, time="days", event={"died": 1}, by="arm")
    plot = table.compare("Placebo").subgroups("site").plot()
    assert "NE" in texts(plot._layout_of(), "text_columns")
    assert any("NE, not estimable" in n for n in plot.notes)


def test_the_interval_has_its_method_also_if_the_table_prints_none():
    """The lines were drawn, but nothing said that they are 90% CI, or how made."""
    people = PEOPLE[PEOPLE["arm"] != "High"]
    said = ts.summary(people, "days", by="arm")
    own = "90% CI: t interval, unequal variances."
    plain = said.compare("Placebo", "difference", confidence=0.9).plot()
    assert plain.notes == (own,)
    full = said.compare("Placebo", "difference (ci)").plot()
    assert full.notes == ("Difference in means: t interval, unequal variances.",)
    table = ts.survival(people, time="days", event={"died": 1}, by="arm")
    ratio = table.compare("Placebo", "hazard ratio").subgroups("sex").plot()
    assert "95% CI: Wald interval on the log scale." in ratio.notes
    assert not any("% CI:" in n for n in compared(["Placebo", "Drug"]).plot().notes)
