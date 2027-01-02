"""P-values below each visit, in the means and in the box plot."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(8)
ARMS = ["Placebo", "Low Dose", "High Dose"]
WEEKS = [0, 2, 4, 8]
VISITS = pd.DataFrame(
    [
        {"id": i, "arm": ARMS[i % 3], "week": w, "sex": "Female" if i % 2 else "Male",
         "value": np.exp(3 + (i % 3) * w / 40 + RNG.normal(0, 0.25))}
        for i in range(90) for w in WEEKS
    ]
)  # fmt: skip
SAID = {"x": "week", "by": "arm", "id": "id", "levels": {"arm": ARMS}}
MANY = "The p-values are not adjusted for multiple comparisons."


def means(table=VISITS, **more):
    return ts.plot.means(table, "value", **{**SAID, **more})


def boxes(table=VISITS, **more):
    return ts.plot.boxplot(table, "value", **{**SAID, **more})


def rows(plot, panel=0):
    """Below the axis: each row by its name, those of the p-values only."""
    found = texts(plot._layout_of(), "axis_table")
    heads = [i for i, t in enumerate(found) if t.startswith("p-value")]
    found = found[heads[panel] :]
    n = len(WEEKS) + 1
    if len(found) > 1 and found[1] in ARMS:
        found = found[1:]
    out = {}
    while found and (found[0] in ARMS or found[0].startswith("p-value")):
        out[found[0]] = found[1:n]
        found = found[n:]
    return out


def of_table(stats, table=VISITS):
    """The p-values that the table of the same data prints, by group."""
    people = table[["id", "arm"]].drop_duplicates()
    study = ts.subject_data(people, id="id", by="arm", levels={"arm": ARMS})
    whole = study.table(table[["id", "week", "value"]], row_groups="week")
    whole = whole.add_summary("value", stats=stats)
    found = whole.add_comparison("p-value", reference="Placebo").numbers
    found = found[found["statistic"] == "p"]
    return {k: [*own["text"]] for k, own in found.groupby("group")}


@pytest.mark.parametrize(
    ("stats", "method"),
    [
        ("mean (ci)", "Welch t test"),
        ("median (q1, q3)", "Wilcoxon rank sum test"),
        ("geometric mean (ci)", "Welch t test on the log scale"),
    ],
)
def test_the_p_values_are_those_of_the_table(stats, method):
    want = of_table(stats.split(" (")[0])
    assert {*want} == {"Low Dose", "High Dose"}
    plot = (
        means(stats=stats)
        .add_comparison("p-value", reference="Placebo")
        .axis_table("n", "p-value")
    )
    assert rows(plot) == want
    assert f"p-value: {method}." in plot.notes and MANY in plot.notes
    assert "p-value vs Placebo" in texts(plot._layout_of(), "axis_table")
    own = means(stats=stats, reference="Placebo").axis_table("n", "p-value")
    assert rows(own) == want
    assert f"p-value: {method}." in own.notes


def test_the_box_plot_has_the_same_rows():
    assert rows(
        boxes()
        .add_comparison("p-value", reference="Placebo")
        .axis_table("n", "p-value")
    ) == of_table("median")
    plot = (
        boxes()
        .add_comparison("p-value", reference="Placebo", tests="t test")
        .axis_table("n", "p-value")
    )
    assert rows(plot) == of_table("mean")


def test_the_test_can_be_chosen():
    plot = (
        means()
        .add_comparison("p-value", reference="Placebo", tests="wilcoxon")
        .axis_table("p-value")
    )
    assert rows(plot) == of_table("median")
    assert "p-value: Wilcoxon rank sum test." in plot.notes


def test_all_groups_stay_and_the_values_are_results():
    plain, plot = means(), means().add_comparison("p-value", reference=ARMS[0])
    assert plot._spec.groups == plain._spec.groups
    assert len(plot.numbers) == len(plain.numbers)
    assert {*rows(plot)} == {"Low Dose", "High Dose"}  # without .axis_table()
    found = plot.results.query("statistic == 'p-value'")
    assert len(found) == 2 * len(WEEKS) and {*found["versus"]} == {"Placebo"}


def test_a_hidden_group_has_no_row():
    plot = (
        means()
        .add_comparison("p-value", reference="Placebo")
        .axis_table("p-value")
        .group("Low Dose", visible=False)
    )
    assert [*rows(plot).values()] == [of_table("mean")["High Dose"]]


def test_a_place_without_a_test():
    table = VISITS.copy()
    low = table["arm"] == "Low Dose"
    table.loc[low & (table["week"] == 2) & (table["id"] > 1), "value"] = np.nan
    table.loc[low & (table["week"] == 4), "value"] = np.nan
    plot = (
        means(table)
        .add_comparison("p-value", reference="Placebo")
        .axis_table("p-value")
    )
    assert rows(plot)["Low Dose"][1:3] == ["NE", "NE"]
    assert rows(plot) == of_table("mean", table)
    assert any("NE, not estimable" in n for n in plot.notes)
    alone = means(table).axis_table("mean (sd)")  # one value has no SD
    assert any("NE, not estimable" in n for n in alone.notes)


@pytest.mark.parametrize("stats", ["mean", "median", "geometric mean"])
def test_equal_values_have_no_p_value_and_a_zero_has_no_logarithm(stats):
    table = VISITS.copy()
    table.loc[(table["week"] == 2) & (table["id"] == 1), "value"] = 0
    table.loc[table["week"] == 4, "value"] = 5.0
    want = of_table(stats, table)
    own = means(table, stats=f"{stats} (ci)")
    beside = means(table, stats=f"{stats} (ci)", reference="Placebo")
    for plot in (own.add_comparison("p-value", reference="Placebo"), beside):
        assert rows(plot.axis_table("p-value")) == want


def test_one_mean_or_box_for_each_group():
    here = {"x": None, "where": {"week": 8}}
    for figure in (means, boxes):
        plot = (
            figure(**here)
            .add_comparison("p-value", reference="Placebo", tests="t test")
            .axis_table("n", "p-value")
        )
        found = texts(plot._layout_of(), "axis_table")
        want = [v[-1] for v in of_table("mean").values()]
        assert found[-4:] == ["p-value vs Placebo", "", *want]


def test_two_groups_have_one_row_with_the_heading():
    plot = means(where={"arm": ARMS[:2]}, levels={"arm": ARMS[:2]}).add_comparison(
        "p-value", reference="Placebo"
    )
    assert rows(plot.axis_table("n", "p-value")) == {
        "p-value vs Placebo": of_table("mean")["Low Dose"]
    }


def test_groups_with_common_subjects_are_not_compared():
    plot = (
        means(levels={"arm": and_joined(ARMS, "Any", ARMS)}, total="All", panels="sex")
        .add_comparison("p-value", reference="Placebo")
        .axis_table("p-value")
    )
    assert {*rows(plot)} == {"Low Dose", "High Dose"}
    said = "No p-value for Any and All: they combine other groups."
    assert said in plot.notes
    assert not faults(plot._layout_of())


def test_a_group_that_is_missing_in_a_panel():
    table = VISITS[(VISITS["sex"] == "Male") | (VISITS["arm"] != "Low Dose")]
    plot = (
        means(table, panels="sex")
        .add_comparison("p-value", reference="Placebo")
        .axis_table("n", "p-value")
    )
    assert not faults(plot._layout_of())
    assert "NE" not in " ".join(plot.notes)


@pytest.mark.parametrize("figure", [means, boxes])
def test_below_each_box_and_all_engines(figure):
    plot = (
        figure(pl.from_pandas(VISITS))
        .add_comparison("p-value", reference="Placebo")
        .axis_table("n", "p-value")
    )
    assert {*rows(plot)} == {"Low Dose", "High Dose"}


def test_beside_each_box():
    plot = (
        boxes()
        .add_comparison("p-value", reference="Placebo")
        .axis_table("n", "p-value", beside=True)
        .layout(width=9)
    )
    assert "p-value vs Placebo" in texts(plot._layout_of(), "axis_table")


def compared(plot, to, **words):
    return plot.add_comparison("p-value", reference=to, **words)


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda: means().axis_table("p-value"), ".add_comparison("),
        (lambda: boxes().axis_table("n", "p-value"), ".add_comparison("),
        (lambda: means(by=None).axis_table("p-value"), "by="),
        (lambda: compared(means(levels={"arm": ARMS[:1]}, total="All"), "All")
         .axis_table("p-value"), "'All' combines other groups"),
        (lambda: compared(means(), "all pairs").axis_table("p-value"),
         "several p-values"),
        (lambda: compared(means(reference="Placebo"), "Placebo"), "reference="),
        (lambda: compared(means(), "Placbo"), "'Placebo'"),
        (lambda: compared(means(), "Placebo", tests="anova"), "tests"),
        (lambda: means(test="wilcoxon"), ".add_comparison("),
        (lambda: boxes(test="t test"), ".add_comparison("),
        (lambda: means(reference="Placebo", test="wilcoxon"), ".add_comparison("),
        (lambda: compared(means(by=None), "Placebo"), "by="),
        (lambda: ts.plot.concentration(VISITS, "value", **SAID).axis_table("p-value"),
         "add_table"),
    ],
)  # fmt: skip
def test_clear_messages(call, says):
    with pytest.raises(InputError) as error:
        call()
    assert says in str(error.value)


def test_all_pairs_of_two_groups_is_one_comparison():
    plot = means(levels={"arm": ARMS[:2]}, where={"arm": ARMS[:2]}).add_comparison(
        "p-value", reference="all pairs"
    )
    assert "p-value vs Placebo" in texts(plot.axis_table("p-value")._layout_of())
    three = (
        boxes()
        .add_comparison("p-value", reference="all pairs")
        .add_bracket("Low Dose", "High Dose", x=8)
    )
    assert MANY not in three.notes


# ---- p-values of a model, with add_table()

PEOPLE = VISITS.drop_duplicates("id")[["id", "arm"]]
P = pd.DataFrame(
    {
        "arm": ["Low Dose"] * 4 + ["High Dose"] * 4, "week": WEEKS * 2,
        "p": ["0.11", "0.12", "0.13", "0.14", "0.21", "0.22", "0.23", "0.24"],
    }
)  # fmt: skip


@pytest.mark.parametrize("name", ["means", "boxplot"])
def test_added_rows_keep_every_group_of_the_subjects(name):
    study = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS})
    values = VISITS.drop(columns="arm")
    plot = getattr(study.plot, name)(values, "value", x="week").add_table(P, text="p")
    found = texts(plot._layout_of(), "axis_table")
    assert found[-11:] == [
        "p", "Low Dose", *P["p"][:4], "High Dose", *P["p"][4:],
    ]  # fmt: skip


def test_two_numbers_for_one_place_are_an_error():
    with pytest.raises(InputError, match="by="):
        means().add_table(P.rename(columns={"arm": "dose"}), text="p")
    with pytest.raises(InputError, match="two rows"):
        means().add_table(pd.concat([P, P]), text="p")


def test_own_p_values_stand_in_place_of_the_calculated_ones():
    plot = (
        means()
        .add_comparison("p-value", reference="Placebo")
        .axis_table("p-value")
        .add_table(P, text="p", label="p-value")
    )
    found = texts(plot._layout_of(), "axis_table")
    assert "0.11" in found and "p-value: Welch t test." not in plot.notes
