"""Forest plot: faults that were found when its page was written, and rows by name."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts
from scipy import stats

import tabsummary as ts
from tabsummary import InputError

ROWS = pd.DataFrame(
    {
        "part": ["", "Sex", "Sex", "Smoker", "Smoker", "Diabetes", "Diabetes"],
        "name": ["All patients", "Women", "Men", "Yes", "No", "Yes", "No"],
        "hr": [0.71, 0.65, 0.78, 0.7, 0.75, 0.8, 0.6],
        "conf_low": [0.55, 0.45, 0.55, 0.5, 0.6, 0.5, 0.4],
        "conf_high": [0.92, 0.94, 1.1, 0.98, 0.99, 1.2, 0.9],
    }
)
rng = np.random.default_rng(5)
PEOPLE = pd.DataFrame(
    {
        "id": range(210),
        "arm": ["Placebo", "Drug", "High"] * 70,
        "sex": rng.choice(["Women", "Men"], 210),
        "days": rng.exponential(300, 210).round() + 1,
        "died": rng.integers(0, 2, 210),
    }
)


def draw(data=ROWS, **more):
    said = {"label": "name", "estimate": "hr", "conf_low": "conf_low",
    "conf_high": "conf_high",
            "row_groups": "part", "measure": "Hazard ratio"}  # fmt: skip
    return ts.plot.forest(data, **{**said, **more})


def heights(page):
    """By text beside the plot: its place from the bottom of the page."""
    found = {"".join(r.text for r in t.line): t for t in page.texts}
    return {k: t.y + 0.36 * t.font.size for k, t in found.items()}


# ---- p-values of a table


def compared(arms=("Placebo", "Drug"), *words, people=PEOPLE, subgroups="sex"):
    people = people[people["arm"].isin(arms)]
    table = ts.table(people, id="id", columns="arm", subgroups=subgroups)
    table = table.add_survival(
        time="days", time_unit="days", event={"died": 1}, stats="events"
    )
    return table.add_comparison("hazard ratio (ci)", *words, reference="Placebo")


def test_each_kind_of_p_value_can_be_asked_for():
    plot = ts.plot.forest(compared(("Placebo", "Drug"), "p-value",
                                   "interaction p-value"))  # fmt: skip
    only = plot.text_columns("estimate", "p for interaction")._layout_of()
    said = texts(only, "text_columns")
    assert "Interaction" in said and said.count("p-value") == 1
    only = plot.text_columns("p-value")._layout_of()
    said = texts(only, "text_columns")
    assert "Interaction" not in said and said.count("p-value") == 1


# ---- a real minus


def test_a_negative_number_has_the_minus_of_the_axis():
    down = ROWS.assign(hr=-ROWS["hr"], conf_low=-ROWS["conf_high"],
    conf_high=-ROWS["conf_low"], n=-3,
                       code="A-1", date="2024-01-31")  # fmt: skip
    plot = draw(down, measure="Difference", columns=["n", "code", "date"])
    page = plot._layout_of()
    said = texts(page)
    assert "\N{MINUS SIGN}0.65 (\N{MINUS SIGN}0.94, \N{MINUS SIGN}0.45)" in said
    assert {"\N{MINUS SIGN}3", "A-1", "2024-01-31"} <= {*said}
    assert not [t for t in said if t.startswith("-")]
    comma = texts(plot.formats(decimal_mark=",")._layout_of())
    assert "\N{MINUS SIGN}0,65 (\N{MINUS SIGN}0,94; \N{MINUS SIGN}0,45)" in comma


def test_a_minus_is_found_by_the_one_of_the_keyboard():
    down = ROWS.assign(
        hr=-ROWS["hr"], conf_low=-ROWS["conf_high"], conf_high=-ROWS["conf_low"]
    )
    plot = draw(down, measure="Difference").x_axis(ticks=[-1, 0])
    said = texts(
        plot.replace_text({"-1": "Less", "-0.65 (-0.94, -0.45)": "Mine"})._layout_of()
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


def test_minor_ticks_of_ratios():
    page = draw().x_axis(minor_ticks=True)._layout_of()
    places = page.plots[0].x.small
    assert places and all(0.4 < v < 1.3 for v in places)
    assert any(v == pytest.approx(0.9) for v in places)
    change = draw(line=0).x_axis(ticks=[0.5, 0.6, 1])
    with pytest.raises(InputError, match=r'minor_ticks="every 1"'):
        change.x_axis(minor_ticks=True)


# ---- results


def test_an_estimate_that_cannot_be_calculated():
    """Nobody of one group had the event: the ratio has no interval."""
    people = pd.DataFrame({"id": range(40), "arm": ["A", "B"] * 20})
    events = pd.DataFrame({"id": [1, 3, 5, 0, 1], "term": ["Rash"] * 3 + ["Ache"] * 2})
    study = ts.subject_data(people, id="id", by="arm")
    table = study.table(events).add_count("term")
    table = table.add_comparison("risk ratio (ci)", "p-value", reference="A")
    found = ts.plot.forest(table).results.set_index(["label", "statistic"])
    assert found.loc[("Ache", "risk ratio"), "value"] == 1
    assert np.isnan(found.loc[("Rash", "risk ratio ci low"), "value"])
    assert found.loc[("Rash", "risk ratio"), "text"] == "NE"
    # 3 of 40 subjects, so 1.5 are expected in each arm: fewer than 5
    method = found.loc[("Rash", "p-value"), "method"]
    assert method == "Chi-square test, small expected counts"


def test_the_p_values_in_the_results_are_those_of_the_chosen_test():
    """With a Wilcoxon test, the results had the p-value of the t-test."""
    rng = np.random.default_rng(5)
    data = pd.DataFrame({"id": range(90), "arm": ["A", "B", "C"] * 30,
                         "x": rng.lognormal(1, 1, 90)})  # fmt: skip
    table = ts.table(data, id="id", columns="arm").add_summary("x")
    table = table.add_comparison(
        "difference (ci)", "p-value", reference="A", tests="wilcoxon"
    )
    found = ts.plot.forest(table).results.query("statistic == 'p-value'")
    groups = {k: own["x"] for k, own in data.groupby("arm")}
    for group, p in zip(found["group"], found["value"], strict=True):
        want = stats.ranksums(groups[group], groups["A"]).pvalue
        assert p == pytest.approx(want, rel=0.02)


# ---- the axis


def test_the_axis_names_both_groups_that_are_compared():
    """A difference said only "minus Placebo", minus from what?"""
    two = PEOPLE[PEOPLE["arm"] != "High"]
    table = ts.table(two, id="id", columns="arm").add_count("sex")
    plot = ts.plot.forest(table.add_comparison("difference (ci)", reference="Placebo"))
    said = texts(plot._layout_of(), "axis_labels")
    assert said == ["Difference (Drug minus Placebo)"]
    ratio = ts.plot.forest(compared())._layout_of()
    assert texts(ratio, "axis_labels") == ["Hazard ratio (Drug / Placebo)"]


def test_ratios_of_zero_have_a_place_on_a_linear_axis():
    data = ROWS.assign(hr=[0, *ROWS["hr"][1:]], conf_low=[0, *ROWS["conf_low"][1:]])
    log = draw(data)._layout_of()
    assert [(m.group, way) for m, _, _, way in log.plots[0].arrows] == [
        ("All patients", -1)
    ]
    page = draw(data).x_axis(scale="linear")._layout_of()
    assert not page.plots[0].arrows and not page.notes
    assert page.plots[0].x.scale.low < 0
    assert draw().x_axis(scale="linear")._layout_of().plots[0].x.scale.low > 0


def test_a_model_names_its_measure_and_its_interval_once():
    table = ts.table(PEOPLE, id="id").add_model(
        "logistic", event={"died": 1}, predictors="sex", classes="sex",
        reference={"sex": "Men"},
    )  # fmt: skip
    page = ts.plot.forest(table)._layout_of()
    assert texts(page, "axis_labels") == ["Odds ratio"]
    assert " ".join(texts(page, "text_columns")).count("95% CI") == 1


def test_the_diamond_is_not_smaller_than_the_squares():
    """The painter evens out the symbols. The figure made the diamond smaller again."""
    page = draw(overall="All patients")._layout_of()
    sizes = {
        m.own["marker"]: m.own["markersize"]
        for m in page.plots[0].panel.marks
        if m.part == "points"
    }
    assert sizes["D"] == sizes["s"]


def test_ne_in_a_subgroup_is_explained():
    people = PEOPLE[PEOPLE["arm"] != "High"]
    people = people.assign(site=["A", "B"] * 69 + ["C", "C"], died=[0, 1] * 70)
    people.loc[people["site"] == "C", "died"] = 0
    plot = ts.plot.forest(compared(people=people, subgroups="site"))
    assert "NE" in texts(plot._layout_of(), "text_columns")
    assert any("NE, not estimable" in n for n in plot.notes)


def test_the_interval_has_its_level_and_its_method():
    people = PEOPLE[PEOPLE["arm"] != "High"]
    table = ts.table(people, id="id", columns="arm").add_summary("days")
    plot = ts.plot.forest(
        table.add_comparison("difference (90% ci)", reference="Placebo")
    )
    assert "(90% CI)" in texts(plot._layout_of(), "text_columns")
    assert plot.notes == ("Difference in means: t interval, unequal variances.",)
