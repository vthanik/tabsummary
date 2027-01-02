"""The note on added points, lines and bars that the figure has no place for."""

import pandas as pd
import pytest

import tabsummary as ts

DATA = pd.DataFrame({
    "arm": [*"AAAAABBBBBCCCCC"],
    "value": [*range(1, 16)],
})  # fmt: skip
"""B has 6 to 10. C, which the figures leave out, has 11 to 15."""
PLACE = "of a group or a place that the figure lacks."


def boxes():
    return ts.plot.boxplot(DATA, "value", by="arm", levels={"arm": ["A", "B"]})


def lost(notes):
    return [n for n in notes if "added" in n]


def test_two_steps_have_one_note_with_the_sum():
    plot = boxes().add_points(where={"value": ">8"})
    assert lost(plot.notes) == [f"Not shown: 5 added points {PLACE}"]
    plot = plot.add_points(where={"value": [10, 15]}, color="red")
    assert lost(plot.notes) == [f"Not shown: 6 added points {PLACE}"]
    one = boxes().add_points(where={"value": [10, 15]})
    assert lost(one.notes) == [f"Not shown: 1 added point {PLACE}"]


def test_a_sum_for_points_without_a_panel_and_another_for_tables():
    plot = ts.plot.scatter(DATA, "value", "value", panels="arm",
                           levels={"arm": ["A", "B"]})  # fmt: skip
    for _ in range(2):
        plot = plot.add_points(where={"value": [10, 15]})
    assert lost(plot.notes) == ["Not shown: 2 added points that belong to no panel."]
    means = DATA.assign(x=1.0)
    plot = plot.add_table(means, x="value", text="arm")
    assert lost(plot.notes) == [
        "Not shown: 2 added points that belong to no panel.",
        "Not shown: 5 added values that belong to no panel.",
    ]


@pytest.mark.parametrize(("letters", "head"), [
    (True, "A, B: "), ("a", "a, b: "), (False, "Figure 1, Figure 2: "),
])  # fmt: skip
def test_in_a_combined_figure_the_note_names_the_figures(letters, head):
    plot = boxes().add_points(where={"value": ">8"}).add_footnote("Data of 2026.")
    both = ts.plot.combine([plot, plot], letters=letters)
    notes = both._sheet()[0].notes
    assert lost(notes) == [f"{head}Not shown: 5 added points {PLACE}"]
    assert "Data of 2026." in notes  # a number, and no count
    told = both.__tabreport__()["add_footnote"]
    assert lost(told) == lost(notes)
