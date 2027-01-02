"""``.add_comparison()``: how much the groups differ, as a step after the figure."""

import numpy as np
import pandas as pd
import pytest
from looking import and_joined, faults, texts
from scipy.stats import CensoredData, chi2_contingency, logrank, mannwhitneyu, ttest_ind

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(12)
ARMS = ["Placebo", "Low", "High"]
N = 120
PEOPLE = pd.DataFrame(
    {
        "id": range(N), "arm": [ARMS[i % 3] for i in range(N)],
        "sex": ["F" if i % 2 else "M" for i in range(N)],
        "days": RNG.exponential(200, N).round() + 1, "died": RNG.integers(0, 2, N),
        "alt": RNG.normal(30, 5, N) + [2 * (i % 3) for i in range(N)],
        "answer": np.where(RNG.random(N) < [0.3 + 0.2 * (i % 3) for i in range(N)],
                           "Yes", "No"),
    }
)  # fmt: skip
EVENTS = pd.DataFrame(
    [(i, t) for i in range(N) for t in ("Rash", "Cough") if RNG.random() < 0.3],
    columns=["id", "term"],
)
SAID = {"by": "arm", "id": "id", "levels": {"arm": ARMS}}


def box(**more):
    return ts.plot.boxplot(PEOPLE, "alt", **{**SAID, **more})


def curves(**more):
    said = {"time": "days", "event": {"died": 1}}
    return ts.plot.survival(PEOPLE, **{**said, **SAID, **more})


def dots(**more):
    return ts.plot.dots(EVENTS, "term", **{**SAID, "subject_data": PEOPLE, **more})


def bars(**more):
    return ts.plot.bars(PEOPLE, "answer", **{**SAID, **more})


def values(plot, statistic="p-value"):
    rows = plot.results
    rows = rows[rows["statistic"] == statistic]
    return {(a, b): v for a, b, v in zip(rows["versus"], rows["group"], rows["value"],
                                         strict=True)}  # fmt: skip


def one_arm(name):
    return PEOPLE[PEOPLE["arm"] == name]


# ---- the numbers


def test_the_p_values_are_those_of_scipy():
    placebo = one_arm("Placebo")
    plain = values(box().add_comparison("p-value", reference="Placebo"))
    t_test = values(
        box().add_comparison("p-value", reference="Placebo", tests="t test")
    )
    ranks = values(curves().add_comparison("p-value", reference="Placebo"))
    for arm in ("Low", "High"):
        other, pair = one_arm(arm), ("Placebo", arm)
        want = mannwhitneyu(other["alt"], placebo["alt"], method="asymptotic").pvalue
        assert plain[pair] == pytest.approx(want)
        want = ttest_ind(other["alt"], placebo["alt"], equal_var=False).pvalue
        assert t_test[pair] == pytest.approx(want)
        a, b = (CensoredData.right_censored(g["days"], g["died"] == 0)
                for g in (other, placebo))  # fmt: skip
        assert ranks[pair] == pytest.approx(logrank(a, b).pvalue)


def test_the_difference_with_a_level_and_a_method():
    plot = dots().add_comparison("difference (90% wald ci)", reference="Placebo")
    has = EVENTS.drop_duplicates().merge(PEOPLE[["id", "arm"]])
    has = has[has["term"] == "Rash"]["arm"].value_counts() / (N / 3)
    d = has["High"] - has["Placebo"]
    half = 1.6448536 * np.sqrt(sum(p * (1 - p) / (N / 3)
                                   for p in (has["High"], has["Placebo"])))  # fmt: skip
    row = plot.numbers.query("name == 'Rash' and group == 'High'").iloc[0]
    assert row["estimate"] == pytest.approx(100 * d)
    assert row["conf_low"] == pytest.approx(100 * (d - half), abs=1e-4)
    assert row["conf_high"] == pytest.approx(100 * (d + half), abs=1e-4)


def test_all_pairs_are_every_two_groups():
    pairs = values(box().add_comparison("p-value", reference="all pairs"))
    assert {*pairs} == {("Placebo", "Low"), ("Placebo", "High"), ("Low", "High")}


def test_two_groups_need_no_reference_for_a_p_value():
    two = {
        "where": {"arm": ["Placebo", "High"]},
        "levels": {"arm": ["Placebo", "High"]},
    }
    found = values(bars(**two).add_comparison("p-value"))
    both = PEOPLE[PEOPLE["arm"] != "Low"]
    want = chi2_contingency(pd.crosstab(both["arm"], both["answer"]), correction=False)
    assert [*found.values()] == pytest.approx([want.pvalue])
    with pytest.raises(InputError, match="write reference=, the group that the others"):
        curves(**two).add_comparison("hazard ratio (ci)")
    with pytest.raises(InputError, match="write reference=, the group that the others"):
        box().add_comparison("p-value")


# ---- the figure


@pytest.mark.parametrize("figure", [box, curves, dots, bars])
def test_no_group_is_removed(figure):
    plain = figure()
    words = ["difference (ci)"] if figure is dots else ["p-value"]
    plot = figure().add_comparison(*words, reference="Low")
    assert plot._spec.groups == plain._spec.groups
    assert set(plot.numbers["group"]) == set(ARMS)
    assert faults(plot._layout_of()) == []


def test_steps_before_and_after_give_the_same_figure():
    def look(plot):
        return plot.title("Figure 1").theme("journal").points(alpha=0.5).layout(width=5)

    def tested(plot):
        return plot.add_comparison("p-value", reference="Placebo")

    early, late = tested(look(box())), look(tested(box()))
    assert early._bytes("png", 60) == late._bytes("png", 60)
    assert "Figure 1" in texts(early._layout_of(), "title")
    drawn = []
    plot = tested(box().customize(lambda figure, axes: drawn.append(1)))
    plot._bytes("png", 50)
    assert drawn


def test_a_second_call_adds_to_the_first():
    both = curves().add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    one = curves().add_comparison("hazard ratio (ci)", reference="Placebo")
    assert values(one) == {} and values(one, "hazard ratio")
    assert values(one.add_comparison("p-value")) == values(both)
    with pytest.raises(InputError, match="compared with 'Placebo' already"):
        one.add_comparison("p-value", reference="Low")


def test_the_p_values_stand_below_the_axis_until_a_bracket_prints_them():
    plain = box()
    plot = plain.add_comparison("p-value", reference="Placebo")
    assert "p-value vs Placebo" in texts(plot._layout_of(), "axis_table")
    assert "p-value vs Placebo" not in texts(plain._layout_of(), "axis_table")
    shown = plot.add_bracket("Placebo", "High")
    assert "p-value vs Placebo" not in texts(shown._layout_of(), "axis_table")
    (said,) = [t for t in texts(shown._layout_of(), "data_labels") if "p = " in t]
    assert said in {f"p = {v:.3f}" for v in values(plot).values()} | {"p = <0.001"}


def test_the_texts_at_the_two_sides():
    plot = dots().add_comparison(
        "difference (ci)", reference="Placebo", favors=["Less", "More"]
    )
    assert {"← Less", "More →"} <= {*texts(plot._layout_of())}
    with pytest.raises(InputError, match=r"favors= is for the figure dots\(\)"):
        box().add_comparison("p-value", reference="Placebo", favors=["Less", "More"])
    with pytest.raises(InputError, match="favors= is two texts"):
        dots().add_comparison("difference (ci)", reference="Placebo", favors="Less")


# ---- who takes part


@pytest.mark.parametrize("figure", [box, curves, bars])
def test_groups_that_combine_others_take_no_part_in_a_test(figure):
    levels = {"arm": and_joined(ARMS, "Any dose", ARMS[1:])}
    plot = figure(levels=levels, total="All")
    with pytest.raises(InputError, match="'Any dose' combines other groups"):
        plot.add_comparison("p-value", reference="Any dose")
    tested = plot.add_comparison("p-value", reference="Placebo")
    assert {b for _, b in values(tested)} == {"Low", "High"}
    assert {"Any dose", "All"} <= set(tested._spec.groups)
    note = {
        box: "No p-value for Any dose and All: they combine other groups.",
        curves: "No p-value for Any dose: it combines other groups.",
    }  # fmt: skip
    assert note.get(figure) in (None, *tested.notes)


@pytest.mark.parametrize("figure", [box, curves, bars])
def test_groups_in_panels_of_their_own_are_not_compared(figure):
    with pytest.raises(InputError, match=r"nothing stands side by side.*panels="):
        figure(panels="arm").add_comparison("p-value", reference="Placebo")
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    with pytest.raises(InputError, match=r"nothing stands side by side.*panels="):
        study.plot.boxplot("alt", panels="arm").add_comparison(
            "p-value", reference="Placebo"
        )
    beside = figure(panels="sex").add_comparison("p-value", reference="Placebo")
    assert len(beside.results.query("statistic == 'p-value'")) >= 4


def test_a_volcano_plot_is_itself_a_comparison():
    said = {**SAID, "subject_data": PEOPLE}
    with pytest.raises(InputError, match=r"reference=: write the group"):
        ts.plot.volcano(EVENTS, "term", **said)
    with pytest.raises(InputError, match="nothing stands side by side"):
        ts.plot.volcano(EVENTS, "term", reference="Placebo", panels="arm", **said)
    with pytest.raises(InputError, match="compares no groups"):
        ts.plot.volcano(EVENTS, "term", reference="Placebo", **said).add_comparison(
            "p-value"
        )


# ---- what is wrong is said


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda: box().add_comparison(), r"say what is compared, .*\"p-value\""),
        (lambda: box().add_comparison("p", reference="Placebo"),
        "'p' is no comparison"),
        (lambda: box().add_comparison("p-value (ci)", reference="Low"),
        'write "p-value"'),
        (lambda: curves().add_comparison("hazard ratio", reference="Low"),
         r'write "hazard ratio \(ci\)"'),
        (lambda: box().add_comparison("p-value", reference="Plcebo"), "mean 'Placebo'"),
        (lambda: box().add_comparison("p-value", reference="Low", tests="anova"),
        "tests"),
        (lambda: curves().add_comparison("hazard ratio (ci)", reference="Low",
                                         tests="log-rank"), 'test of the "p-value"'),
        (lambda: dots().add_comparison("difference (ci)", "risk ratio (ci)",
        reference="Low"),
         "room for one of"),
        (lambda: box(by=None).add_comparison("p-value"), "one group.*by="),
        (lambda: ts.plot.scatter(PEOPLE, "alt", "days").add_comparison("p-value"),
         "a scatter plot compares no groups"),
    ],
)  # fmt: skip
def test_a_wrong_word_says_what_to_write(call, says):
    with pytest.raises(InputError, match=says):
        call()


@pytest.mark.parametrize("word", ["compare", "test", "reference"])
@pytest.mark.parametrize("figure", [box, curves])
def test_the_old_words_lead_to_the_step(figure, word):
    with pytest.raises(InputError, match=r"\.add_comparison\("):
        figure(**{word: "Placebo"})


def test_an_editor_offers_the_step_only_where_it_works():
    assert "add_comparison" in dir(box())
    assert "add_comparison" not in dir(ts.plot.scatter(PEOPLE, "alt", "days"))


# ---- a page without the group that the others are compared with

GONE = PEOPLE[~((PEOPLE["arm"] == "Placebo") & (PEOPLE["sex"] == "M"))]
NE = "Abbreviation: NE, not estimable."
END = {"time": "days", "event": {"end": 1}, "competing": {"end": 2}}
WITHOUT = {
    "boxplot": lambda **more: ts.plot.boxplot(GONE, "alt", **SAID, **more),
    "bars": lambda **more: ts.plot.bars(GONE, "answer", **SAID, **more),
    "means": lambda **more: ts.plot.means(
        GONE.assign(visit="Week 1"), "alt", x="visit", **SAID, **more
    ),
    "survival": lambda **more: ts.plot.survival(
        GONE, time="days", event={"died": 1}, **SAID, **more
    ),
    "cumulative_incidence": lambda **more: ts.plot.cumulative_incidence(
        GONE.assign(end=[i % 3 for i in range(len(GONE))]), **END, **SAID, **more
    ),
}


@pytest.mark.parametrize("name", WITHOUT)
@pytest.mark.parametrize("split", ["pages", "panels"])
def test_without_the_reference_a_p_value_is_not_estimable(name, split):
    plot = WITHOUT[name](**{split: "sex"}).add_comparison(
        "p-value", reference="Placebo"
    )
    last = plot._pages()[-1]
    assert texts(last._layout_of()).count("NE") >= 2
    assert NE in last.notes
    rows = plot.results
    rows = rows[(rows["statistic"] == "p-value") & (rows["versus"] == "Placebo")]
    here = rows[rows["sex" if split == "pages" else "panel"] == "M"]
    assert {*here["group"]} == {"Low", "High"}
    assert {*here["text"]} == {"NE"} and here["value"].isna().all()
    there = rows.drop(here.index)
    assert {*there["group"]} == {"Low", "High"} and there["value"].notna().all()
    assert not any("p-value: not estimable." in n for n in plot.notes)


def test_a_ratio_without_the_reference_is_not_estimable_too():
    plot = WITHOUT["cumulative_incidence"](pages="sex")
    plot = plot.add_comparison("hazard ratio (ci)", reference="Placebo")
    rows = plot.results
    rows = rows[(rows["statistic"] == "hazard ratio") & (rows["sex"] == "M")]
    assert [*rows["text"]] == ["NE", "NE"]


def test_a_test_of_constant_values_is_in_the_results():
    same = PEOPLE.assign(alt=5.0, answer="Yes")
    box = ts.plot.boxplot(same, "alt", **SAID)
    bars = ts.plot.bars(same, "answer", **SAID)
    for one in (box.add_comparison("p-value", reference="Placebo", tests="t test"),
                bars.add_comparison("p-value", reference="Placebo")):  # fmt: skip
        rows = one.results
        rows = rows[rows["statistic"] == "p-value"]
        assert [*rows["group"]] == ["Low", "High"] and {*rows["text"]} == {"NE"}
        assert texts(one._layout_of()).count("NE") == 2 and NE in one.notes
        assert not any("multiple comparisons" in n for n in one.notes)


# ---- the statistics in the legend


def test_the_first_call_of_add_stats_replaces_and_the_next_ones_add():
    def printed(plot):
        return {t for t in texts(plot._layout_of(), "add_stats") if t[0] in "EM"}

    assert printed(curves()) == {"Events / N", "Median (95% CI)"}
    one = curves().add_stats("events")
    assert printed(one) == {"Events / N"}
    assert printed(one.add_stats("median")) == {"Events / N", "Median (95% CI)"}
    assert printed(one.add_stats(fontsize=7)) == {"Events / N"}


BOTH = ("hazard ratio (ci)", "p-value")
MADE = {"Hazard ratio (95% CI)", "p-value"}


def headings(plot):
    """Of the statistics in the legend, for all pictures together."""
    return [
        t for p in plot._pages() for t in texts(p._layout_of(), "add_stats")
        if t.startswith(("Events", "Median", "Hazard", "HR", "p-"))
    ]  # fmt: skip


@pytest.mark.parametrize("pages", [None, "sex"])
def test_add_stats_never_removes_what_add_comparison_added(pages):
    after = (
        curves(pages=pages)
        .add_comparison(*BOTH, reference="Placebo")
        .add_stats("median")
    )
    before = (
        curves(pages=pages)
        .add_stats("median")
        .add_comparison(*BOTH, reference="Placebo")
    )
    here = [{"Median (95% CI)", *MADE}] * (2 if pages else 1)
    for plot in (after, before):
        assert [{*headings(p)} for p in plot._pages()] == here
        assert any(n.startswith("Hazard ratio: Cox") for n in plot.notes)
        assert any(n.startswith("p-value: log-rank") for n in plot.notes)
    assert headings(after) == headings(before)
    assert not headings(after.add_stats(visible=False))


def test_the_competing_risks_keep_their_comparison_too():
    data = PEOPLE.assign(end=[i % 3 for i in range(N)])
    plot = ts.plot.cumulative_incidence(
        data, time="days", event={"end": 1}, competing={"end": 2}, **SAID
    )
    made = plot.add_comparison(*BOTH, reference="Placebo").add_stats("events")
    assert {*headings(made)} == {"Events / N", *MADE}


def test_add_stats_can_name_a_comparison_that_comes_later():
    said = {"hazard ratio": "HR"}
    before = curves().add_stats(said).add_comparison(*BOTH, reference="Placebo")
    after = curves().add_comparison(*BOTH, reference="Placebo").add_stats(said)
    assert headings(before) == headings(after) == ["HR", "p-value"]
    never = curves().add_stats("hazard ratio")
    says = r"'hazard ratio' needs a comparison\. Write \.add_comparison\(\"hazard"
    with pytest.raises(InputError, match=says):
        never.notes  # noqa: B018
    other = (
        curves()
        .add_comparison("p-value", reference="Placebo")
        .add_stats("hazard ratio")
    )
    says = r"was not compared\. Add \.add_comparison\(\"hazard ratio \(ci\)\"\)"
    with pytest.raises(InputError, match=says):
        other.notes  # noqa: B018
    assert "Hazard ratio (95% CI)" in headings(
        other.add_comparison("hazard ratio (ci)")
    )


# ---- the level of an interval stands in its word


def competing(**more):
    data = PEOPLE.assign(end=[i % 3 for i in range(N)])
    return ts.plot.cumulative_incidence(data, **{**END, **SAID, **more})


def same(one, other):
    """The same picture, with the same numbers behind it."""
    assert one._bytes("svg") == other._bytes("svg")
    pd.testing.assert_frame_equal(one.results, other.results)
    pd.testing.assert_frame_equal(one.numbers, other.numbers)


@pytest.mark.parametrize("draw", [curves, competing])
@pytest.mark.parametrize("pages", [None, "sex"])
def test_the_level_of_a_ratio_is_the_level_of_the_figure(draw, pages):
    more = {"pages": pages, "times": 100, "time_unit": "days"}
    ratio = "hazard ratio (90% ci)", "p-value"
    want = (
        draw(confidence=0.9, **more).add_comparison(*BOTH, reference="Placebo").bands()
    )
    same(draw(**more).bands().add_comparison(*ratio, reference="Placebo"), want)
    same(
        draw(confidence=0.9, **more)
        .add_comparison(*ratio, reference="Placebo")
        .bands(),
        want,
    )
    assert "Hazard ratio (90% CI)" in headings(want)
    usual = draw(**more).add_comparison(*BOTH, reference="Placebo").bands()
    assert not want.results["value"].equals(usual.results["value"])


@pytest.mark.parametrize(("draw", "word"), [(curves, "median"), (competing, "at 100")])
def test_a_word_of_add_stats_can_have_a_level(draw, word):
    more = {"times": 100, "time_unit": "days"}
    want = draw(confidence=0.9, **more).add_comparison(*BOTH, reference="Placebo")
    want = want.add_stats(word, "events")
    one = draw(**more).add_stats(f"{word} (90% ci)", "events")
    same(one.add_comparison(*BOTH, reference="Placebo"), want)
    other = draw(**more).add_comparison(*BOTH, reference="Placebo")
    same(other.add_stats(f"{word} (90% ci)", "events"), want)
    same(draw(**more).add_stats(f"{word} (ci)"), draw(**more).add_stats(word))


def test_two_levels_in_a_figure_stop():
    says = "90% and 95%.*one level"
    with pytest.raises(InputError, match=says):
        curves(confidence=0.95).add_comparison(
            "hazard ratio (90% ci)", reference="Placebo"
        )
    with pytest.raises(InputError, match=says):
        curves(confidence=0.95).add_stats("median (90% ci)")
    ninety = curves().add_comparison("hazard ratio (90% ci)", reference="Placebo")
    with pytest.raises(InputError, match=r"95% and 90%.*one level"):
        ninety.add_stats("median (95% ci)")
    with pytest.raises(InputError, match=r"95% and 90%.*one level"):
        curves(times=3, time_unit="days").add_stats("median (90% ci)", "at 3 (95% ci)")
    with pytest.raises(InputError, match="95% and 90%"):
        curves(confidence=0.9).add_stats("median (95% ci)")


def test_an_interval_that_is_not_there_has_no_level():
    with pytest.raises(InputError, match=r"'events' has no interval\. Write"):
        curves().add_stats("events (90% ci)")
    with pytest.raises(InputError, match=r'one method.*"hazard ratio \(90% ci\)"'):
        curves().add_comparison("hazard ratio (90% wald ci)", reference="Placebo")
    with pytest.raises(InputError, match="one method"):
        curves().add_stats("median (90% log ci)")
    roc = ts.plot.roc(PEOPLE.assign(ill=PEOPLE["died"]), "alt", event={"ill": 1})
    assert roc.add_stats("area (95% ci)")._layout_of()
    with pytest.raises(InputError, match=r"confidence=0\.9 where the figure is made"):
        roc.add_stats("area (90% ci)")


# ---- a second call


def test_a_second_call_keeps_the_test_of_the_first():
    first = box().add_comparison("p-value", reference="Placebo", tests="t test")
    second = first.add_comparison("p-value")
    assert values(second) == values(first)
    assert values(second) != values(
        box().add_comparison("p-value", reference="Placebo")
    )
    assert any("t test" in note for note in second.notes)


def test_a_second_call_keeps_the_level_and_the_method_of_the_first():
    names, sides = ("difference (80% newcombe ci)", "difference (ci)"), ("Less", "More")
    first = dots().add_comparison(names[0], reference="Placebo")
    twice = first.add_comparison(names[1], favors=sides)
    usual = dots().add_comparison(names[1], reference="Placebo", favors=sides)
    assert twice.results.equals(first.results) and twice.notes == first.notes
    assert not twice.results.equals(usual.results)
    assert "80% CI" in " ".join(texts(twice._layout_of()))
    first = curves().add_comparison("hazard ratio (80% ci)", reference="Placebo")
    end = "hazard ratio ci low"
    twice = values(first.add_comparison("p-value"), end)
    usual = curves().add_comparison("hazard ratio (ci)", reference="Placebo")
    assert twice == values(first, end) != values(usual, end)


def test_two_p_values_are_said_to_be_not_adjusted():
    said = "The p-values are not adjusted for multiple comparisons."
    plot = box().add_comparison("p-value", reference="Placebo")
    assert len(values(plot)) == 2 and said in plot.notes
    two = box(where={"arm": ["Placebo", "High"]}, levels=None)
    one = two.add_comparison("p-value", reference="Placebo")
    assert len(values(one)) == 1 and said not in one.notes
