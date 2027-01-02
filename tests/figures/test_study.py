"""What is said once for a study."""

from __future__ import annotations

import warnings
from types import SimpleNamespace as Look

import numpy as np
import pandas as pd
import pytest
from looking import texts

import tabsummary as ts
from tabsummary import InputError

R = np.random.default_rng(3)
N = 120
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": R.choice(["Drug", "Placebo"], N),
        "sex": R.choice(["Women", "Men"], N),
        "age": R.normal(60, 9, N).round(1),
        "months": R.exponential(10, N).round(1),
        "died": R.integers(0, 2, N),
    }
)
TIMES = {"time": "months", "event": {"died": 1}}
THEME = Look(fontsize=7, colors=["black", "#777777"])


def study():
    return ts.subject_data(PEOPLE, id="id", by="arm")


def colors(plot):
    looks = plot._looks()
    return {
        m.group: looks.look(m.part, m.group, own=m.own)["color"]
        for m in plot._spec.panels[0].marks
        if m.part in ("lines", "boxes")
    }


# ---- one theme for a study


@pytest.mark.parametrize(
    "draw",
    [
        lambda s: s.plot.survival(**TIMES),
        lambda s: s.plot.boxplot("age"),
        lambda s: s.plot.boxplot("age", pages="sex")._pages()[0],
    ],
    ids=["survival", "boxplot", "page"],
)
def test_a_study_gives_its_theme_to_each_figure(draw):
    plot = draw(study().plot_theme(THEME))
    assert plot._looks().base().size == 7
    assert colors(plot)["Placebo"] == "#777777"
    assert colors(draw(study()))["Placebo"] != "#777777"
    assert colors(plot.group("Placebo", color="#ff0000"))["Placebo"] == "#ff0000"


def test_the_theme_of_a_study_gives_way_to_that_of_a_figure():
    plot = study().plot_theme(THEME).plot.boxplot("age")
    plot = plot.theme(Look(fontsize=10))
    assert plot._looks().base().size == 10
    assert colors(plot)["Placebo"] == colors(study().plot.boxplot("age"))["Placebo"]


def test_a_table_of_the_study_does_not_mind_its_theme():
    themed = study().plot_theme(THEME)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for make in (
            lambda s: s.table().add_summary("age"),
            lambda s: s.table().add_survival(**TIMES, time_unit="months"),
        ):
            assert str(make(themed)) == str(make(study()))


def test_the_forest_figure_of_a_table_has_the_theme_of_the_study():
    def forest(of):
        table = of.table(subgroups="sex").add_survival(**TIMES, time_unit="months")
        table = table.add_comparison("hazard ratio (ci)", reference="Placebo")
        return ts.plot.forest(table)

    assert forest(study().plot_theme(THEME))._looks().base().size == 7
    assert forest(study())._looks().base().size != 7


@pytest.mark.parametrize("wrong", ["dark", None, {"fontsize": 8}, Look])
def test_only_a_theme_is_a_theme(wrong):
    with pytest.raises(InputError, match=r"plot_theme\(\): .*\"?journal"):
        study().plot_theme(wrong)


def test_a_text_that_is_not_there_is_an_error():
    """``.replace_text({"Numbr at risk": ...})`` did nothing, and nobody was told."""
    plot = study().plot.survival(**TIMES).axis_table("at risk")
    wrong = plot.replace_text({"Numbr at risk": "Patients at risk"})
    with pytest.raises(InputError, match=r"replace_text\(\): .*'Number at risk'"):
        wrong._layout_of()
    # What comes later in the chain counts.
    late = study().plot.survival(**TIMES).replace_text({"Number at risk": "Patients"})
    assert "Patients" in texts(late.axis_table("at risk")._layout_of())


# ---- the names of the figures


def test_the_figures_of_a_study_have_the_names_of_the_functions():
    plots = study().plot
    assert {"survival", "boxplot", "flow", "profile"} <= {*dir(plots)}
    assert "forest" not in dir(plots)
    with pytest.raises(AttributeError, match="survival"):
        plots.survivel  # noqa: B018
