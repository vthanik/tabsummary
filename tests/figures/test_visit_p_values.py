"""P-values below each visit, in the means and in the box plot."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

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
    whole = ts.over_time(
        table, "value", time="week", by="arm", id="id", levels={"arm": ARMS}
    )
    frame = whole.stats(stats).compare("Placebo").p_values()
    out = {}
    for r in frame._board.numbers:
        if r["statistic"] == "p":
            out.setdefault(str(r["group"]), []).append(r["text"])
    return out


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
    plot = means(stats=stats, compare="Placebo").axis_table("n", "p")
    assert rows(plot) == want
    assert f"p-value: {method}." in plot.notes and MANY in plot.notes
    assert "p-value vs Placebo" in texts(plot._layout_of(), "axis_table")
    own = means(stats=stats, relative_to="Placebo").axis_table("n", "p")
    assert rows(own) == want
    assert f"p-value: {method}." in own.notes


def test_the_box_plot_has_the_same_rows():
    assert rows(boxes(compare="Placebo").axis_table("n", "p")) == of_table("median")
    plot = boxes(compare="Placebo", test="t test").axis_table("n", "p")
    assert rows(plot) == of_table("mean")


def test_the_test_can_be_chosen():
    plot = means(compare="Placebo", test="wilcoxon").axis_table("p")
    assert rows(plot) == of_table("median")
    assert "p-value: Wilcoxon rank sum test." in plot.notes


def test_all_groups_stay_and_the_values_are_results():
    plain, plot = means(), means(compare=True)
    assert plot._spec.groups == plain._spec.groups
    assert len(plot.numbers) == len(plain.numbers)
    assert plot.notes == plain.notes  # nothing is printed yet
    found = plot.results.query("statistic == 'p'")
    assert len(found) == 2 * len(WEEKS) and {*found["versus"]} == {"Placebo"}


def test_a_hidden_group_has_no_row():
    plot = means(compare="Placebo").axis_table("p").group("Low Dose", visible=False)
    assert [*rows(plot).values()] == [of_table("mean")["High Dose"]]


def test_a_place_without_a_test():
    table = VISITS.copy()
    low = table["arm"] == "Low Dose"
    table.loc[low & (table["week"] == 2) & (table["id"] > 1), "value"] = np.nan
    table.loc[low & (table["week"] == 4), "value"] = np.nan
    plot = means(table, compare="Placebo").axis_table("p")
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
    for word in ("compare", "relative_to"):
        plot = means(table, stats=f"{stats} (ci)", **{word: "Placebo"})
        assert rows(plot.axis_table("p")) == want


def test_one_mean_or_box_for_each_group():
    here = {"x": None, "where": {"week": 8}}
    for figure in (means, boxes):
        plot = figure(compare="Placebo", test="t test", **here).axis_table("n", "p")
        found = texts(plot._layout_of(), "axis_table")
        want = [v[-1] for v in of_table("mean").values()]
        assert found[-4:] == ["p-value vs Placebo", "", *want]


def test_two_groups_have_one_row_with_the_heading():
    plot = means(compare="Placebo", where={"arm": ARMS[:2]}, levels={"arm": ARMS[:2]})
    assert rows(plot.axis_table("n", "p")) == {
        "p-value vs Placebo": of_table("mean")["Low Dose"]
    }


def test_groups_with_common_subjects_are_not_compared():
    plot = means(
        compare="Placebo", pool={"Any": ARMS}, total="All", panels="sex"
    ).axis_table("p")
    assert {*rows(plot)} == {"Low Dose", "High Dose"}
    assert any("common subjects" in n and "All" in n for n in plot.notes)
    assert not faults(plot._layout_of())


def test_a_group_that_is_missing_in_a_panel():
    table = VISITS[(VISITS["sex"] == "Male") | (VISITS["arm"] != "Low Dose")]
    plot = means(table, compare="Placebo", panels="sex").axis_table("n", "p")
    assert not faults(plot._layout_of())
    assert "NE" not in " ".join(plot.notes)


@pytest.mark.parametrize("figure", [means, boxes])
def test_below_each_box_and_all_engines(figure):
    plot = figure(pl.from_pandas(VISITS), compare="Placebo").axis_table("n", "p")
    assert {*rows(plot)} == {"Low Dose", "High Dose"}


def test_beside_each_box():
    plot = boxes(compare="Placebo").axis_table("n", "p", beside=True).layout(width=9)
    assert "p-value vs Placebo" in texts(plot._layout_of(), "axis_table")


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda: means().axis_table("p"), "compare="),
        (lambda: boxes().axis_table("n", "p"), "compare="),
        (lambda: means(by=None).axis_table("p"), "by="),
        (lambda: means(levels={"arm": ARMS[:1]}, total="All", compare="All")
         .axis_table("p"), "nothing could be compared with 'All'"),
        (lambda: means(compare="all pairs").axis_table("p"), "several p-values"),
        (lambda: means(compare="Placebo", relative_to="Placebo"), "relative_to="),
        (lambda: means(compare="Placbo"), "'Placebo'"),
        (lambda: means(compare="Placebo", test="anova"), "test="),
        (lambda: means(test="wilcoxon"), "compare="),
        (lambda: boxes(test="t test"), "compare="),
        (lambda: means(relative_to="Placebo", test="wilcoxon"), "test="),
        (lambda: means(by=None, compare="Placebo"), "by="),
        (lambda: ts.plot.concentration(VISITS, "value", **SAID).axis_table("p"),
         "add_table"),
    ],
)  # fmt: skip
def test_clear_messages(call, says):
    with pytest.raises(InputError) as error:
        call()
    assert says in str(error.value)


def test_all_pairs_of_two_groups_is_one_comparison():
    plot = means(compare="all pairs", levels={"arm": ARMS[:2]}, where={"arm": ARMS[:2]})
    assert "p-value vs Placebo" in texts(plot.axis_table("p")._layout_of())
    three = boxes(compare="all pairs").add_bracket("Low Dose", "High Dose", x=8)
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
    plot = means(compare="Placebo").axis_table("p").add_table(P, text="p")
    found = texts(plot._layout_of(), "axis_table")
    assert "0.11" in found and "p-value: Welch t test." not in plot.notes
