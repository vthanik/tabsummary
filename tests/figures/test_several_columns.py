"""A list of variables: a plot for each of them, as its own call would draw it."""

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary._errors import InputError

RNG = np.random.default_rng(5)
PEOPLE = pd.DataFrame({
    "who": [f"S{i}" for i in range(60)],
    "arm": ["Placebo", "Drug", "Both"] * 20,
    "sex": ["F", "M"] * 30,
    "age": RNG.integers(30, 80, 60),
    "weight": RNG.normal(75, 12, 60).round(1),
    "height": [None, None, *RNG.normal(170, 9, 58).round(0)],
    "days": RNG.integers(0, 700, 60),
    "seen": pd.date_range("2024-01-01", periods=60),
})  # fmt: skip
LABELS = {"age": "Age (years)", "weight": "Weight (kg)"}
COLUMNS = ["age", "weight", "height"]
WORD = {"histogram": "x", "boxplot": "y", "qq": "y"}


def draw(name, columns=COLUMNS, data=PEOPLE, **words):
    said = {WORD[name]: columns, "id": "who", "labels": LABELS, **words}
    return getattr(ts.plot, name)(data, **said)


def rows(frame, panel=None):
    """The numbers without the name of the panel."""
    if panel is not None:
        frame = frame[frame["panel"] == panel]
    return frame.drop(columns="panel").reset_index(drop=True)


@pytest.mark.parametrize("name", WORD)
@pytest.mark.parametrize("by", [None, "arm"])
def test_each_plot_has_the_numbers_of_its_own_call(name, by):
    plot = draw(name, by=by)
    for column in COLUMNS:
        alone = draw(name, column, by=by)
        head = LABELS.get(column, column)
        for what in ("numbers", "results"):
            pd.testing.assert_frame_equal(
                rows(getattr(plot, what), head), rows(getattr(alone, what)),
                check_dtype=False,
            )  # fmt: skip
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize("name", WORD)
def test_each_axis_has_the_range_of_its_column(name):
    page = draw(name)._layout_of()
    which = WORD[name]
    scales = [getattr(p, which).scale for p in page.plots]
    assert scales[0].high < 100 < scales[2].high and scales[2].low > 100
    headings = texts(page, "panel_labels")
    assert all(any(h.startswith(s) for h in headings) for s in (*LABELS.values(), "h"))


def test_a_histogram_of_groups_has_a_row_for_each_group():
    page = draw("histogram", by="arm")._layout_of()
    assert [(p.column, p.row) for p in page.plots] == [
        (c, r) for r in range(3) for c in range(3)
    ]
    assert page.plots[1].panel.name == "Weight (kg), Both"


def test_the_notes_say_which_column_they_are_about():
    notes = draw("histogram", [*COLUMNS, "days"]).notes
    assert any(n.startswith("height: 2 of 60 subjects are not shown") for n in notes)
    width = next(n for n in notes if n.startswith("Each bar"))
    assert width == (
        "Each bar = an interval of width 5 for Age (years), Weight (kg) and height, "
        "100 for days, including the left end and excluding the right end."
    )


def test_a_comparison_is_made_in_each_plot():
    plot = draw("boxplot", by="arm").add_comparison("p-value", reference="Placebo")
    shown = plot.add_bracket()
    found = plot.results
    for column in COLUMNS:
        alone = draw("boxplot", column, by="arm")
        alone = alone.add_comparison("p-value", reference="Placebo").results
        head = LABELS.get(column, column)
        one, two = (
            r.loc[r["statistic"] == "p-value", "value"].tolist()
            for r in (found[found["panel"] == head], alone)
        )
        assert one == two
    assert len(shown._spec.brackets) == 6
    assert faults(shown._layout_of()) == []


def test_the_subjects_of_a_study_need_no_table():
    study = ts.subject_data(PEOPLE, id="who", by="arm", labels=LABELS)
    plot = study.plot.boxplot(["age", "weight"])
    assert [p.name for p in plot._spec.panels] == [*LABELS.values()]


def test_a_step_names_the_plot_that_it_means():
    plot = draw("boxplot")
    with pytest.raises(InputError, match=r"Say in which one: panel='Age \(years\)'"):
        plot.add_refline(y=65)
    with pytest.raises(InputError, match="panel='Age"):
        plot.y_axis(limits=(0, 100))
    assert plot.add_refline(y=65, panel="Age (years)")._layout_of()
    with pytest.raises(InputError, match="Say which one"):
        draw("histogram").add_refline(x=65)
    lying = draw("boxplot", horizontal=True)
    assert faults(lying._layout_of()) == []
    with pytest.raises(InputError, match="Say which one"):
        lying.add_refline(x=65)


def test_a_list_with_one_column_is_this_column():
    one, two = draw("histogram", ["age"]), draw("histogram", "age")
    assert one._bytes("svg") == two._bytes("svg")


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"columns": []}, "y=: the list is empty"),
        ({"columns": ["age", "age"]}, "y=: 'age' is listed twice"),
        ({"columns": ["age", "wieght"]}, "there is no variable 'wieght'"),
        ({"columns": ["age", 3]}, "y=: a variable is a name, not 3"),
        ({"panels": "sex"}, "panels=: each variable has a plot of its own already"),
        ({"uln": 40}, "lln= and uln= are the limits of one variable"),
        ({"labels": {"age": "A", "weight": "A"}}, "'A' is the label of two variables"),
    ],
)
def test_what_is_no_list_of_columns(words, says):
    with pytest.raises(InputError, match=says):
        draw("boxplot", **words)


def test_dates_and_numbers_do_not_stand_together():
    with pytest.raises(InputError, match="seen holds dates"):
        draw("histogram", ["age", "seen"])


def test_pages_of_several_columns():
    plot = draw("boxplot", by="arm", pages="sex")
    assert len(plot._pages()) == 2
    assert [len(p._spec.panels) for p in plot._pages()] == [3, 3]


def test_added_points_stand_in_the_plot_that_is_named():
    plot = draw("boxplot", by="arm")
    with pytest.raises(InputError, match="Say in which one: panel="):
        plot.add_points(y="weight")
    before = [p.y for p in plot._spec.panels]
    new = plot.add_points(y="weight", where={"sex": "F"}, panel="Weight (kg)")._spec
    assert [len([m for m in p.marks if m.key]) for p in new.panels] == [0, 1, 0]
    assert [p.y for p in new.panels][::2] == before[::2]
    assert {p.y.label for p in new.panels} == {""}


def test_columns_with_other_visits_have_their_own_places():
    """Weight has no value in week 4, so its second place is week 8."""
    visits = pd.DataFrame({
        "who": [f"S{i}" for i in range(12)] * 3,
        "visit": np.repeat(["Week 2", "Week 4", "Week 8"], 12),
        "pulse": RNG.normal(70, 5, 36),
        "weight": [*RNG.normal(70, 5, 12), *[None] * 12, *RNG.normal(70, 5, 12)],
    })  # fmt: skip
    plot = ts.plot.boxplot(visits, ["pulse", "weight"], x="visit", id="who")
    page = plot._layout_of()
    assert [p.x.texts for p in page.plots] == [
        ["Week 2", "Week 4", "Week 8"], ["Week 2", "Week 8"],
    ]  # fmt: skip
    assert faults(page) == []
    below = plot.layout(columns=1)._layout_of()
    assert texts(below, "tick_labels").count("Week 2") == 2


def test_a_note_about_boxes_names_the_plot_that_it_counts():
    few = pd.DataFrame({
        "who": range(12), "arm": ["A"] * 3 + ["B"] * 9,
        "one": range(12), "two": range(5, 17),
    })  # fmt: skip
    notes = ts.plot.boxplot(few, ["one", "two"], by="arm", id="who").notes
    says = "1 box would have fewer than 5 values. The values are shown instead."
    assert [n for n in notes if "fewer" in n] == [f"one: {says}", f"two: {says}"]


def test_a_sentence_with_commas_names_the_column_first():
    rows = PEOPLE.assign(one=1)
    notes = draw("histogram", ["age", "one"], rows).notes
    assert next(n for n in notes if n.startswith("Each bar")) == (
        "Each bar = for Age (years) an interval of width 5, including the left end and "
        "excluding the right end; for one one integer value."
    )
