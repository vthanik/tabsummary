"""What is said once for a study, and the figure of a table."""

from __future__ import annotations

import warnings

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
THEME = ts.plot.Theme().font(fontsize=7).group("Placebo", color="#777777").border()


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
        lambda s: s.survival(**TIMES).plot(),
        lambda s: s.survival(**TIMES).compare("Placebo").plot(),
        lambda s: s.split_by("sex")["Men"].plot.boxplot("age"),
    ],
    ids=["survival", "boxplot", "table", "compared", "split"],
)
def test_a_study_gives_its_theme_to_each_figure(draw):
    plot = draw(study().plot_theme(THEME))
    assert plot._looks().base().size == 7
    assert plot._looks().visible("border")
    assert colors(plot)["Placebo"] == "#777777"
    assert colors(draw(study()))["Placebo"] != "#777777"
    assert colors(plot.group("Placebo", color="#ff0000"))["Placebo"] == "#ff0000"


def test_the_theme_of_a_study_gives_way_to_that_of_a_figure():
    plot = study().plot_theme(THEME).plot.boxplot("age")
    plot = plot.theme(ts.plot.Theme().font(fontsize=10))
    assert plot._looks().base().size == 10
    assert not plot._looks().visible("border")


def test_a_table_of_the_study_does_not_mind_its_theme():
    themed = study().plot_theme(THEME)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for make in (lambda s: s.summary("age"), lambda s: s.survival(**TIMES)):
            assert make(themed).frame.equals(make(study()).frame)
        model = themed.model(kind="logistic", event={"died": 1}, predictors=["age"])
        assert model.plot()._looks().base().size == 7


@pytest.mark.parametrize("wrong", ["dark", None, {"fontsize": 8}, ts.plot.Theme])
def test_only_a_theme_is_a_theme(wrong):
    with pytest.raises(InputError, match=r"plot_theme\(\): .*ts\.plot\.Theme\(\)"):
        study().plot_theme(wrong)


# ---- numbers and words of a study


@pytest.mark.parametrize(
    "draw",
    [
        lambda s: s.plot.survival(**TIMES, compare="Placebo").stats("hazard ratio"),
        lambda s: s.plot.boxplot("age").axis_table("mean"),
        lambda s: s.summary("age").compare("Placebo", "difference").plot(),
    ],
    ids=["survival", "boxplot", "forest"],
)
def test_the_decimal_mark_of_a_study_is_that_of_its_figures(draw):
    point, comma = study(), study().texts(decimal_mark=",")
    asked = texts(draw(point).texts(decimal_mark=",")._layout_of())
    assert texts(draw(comma)._layout_of()) == asked != texts(draw(point)._layout_of())
    back = draw(comma).texts(decimal_mark=".")
    assert texts(back._layout_of()) == texts(draw(point)._layout_of())


def test_the_words_of_a_study_are_those_of_its_figures():
    said = study().texts({"Number at risk": "Patients at risk", "Total": "All"})
    page = said.plot.survival(**TIMES).axis_table("at risk")._layout_of()
    assert "Patients at risk" in texts(page) and "Number at risk" not in texts(page)
    said.plot.boxplot("age")._layout_of()  # has no such text, and that is fine
    plot = said.plot.survival(**TIMES).texts({"Number at risk": "Still in the study"})
    assert "Still in the study" in texts(plot._layout_of())


def test_a_text_that_is_not_there_is_an_error():
    """``.texts({"Numbr at risk": ...})`` did nothing, and nobody was told."""
    plot = study().plot.survival(**TIMES).axis_table("at risk")
    wrong = plot.texts({"Numbr at risk": "Patients at risk"})
    with pytest.raises(InputError, match=r"texts\(\): .*'Number at risk'"):
        wrong._layout_of()
    # What comes later in the chain counts.
    late = study().plot.survival(**TIMES).texts({"Number at risk": "Patients"})
    assert "Patients" in texts(late.axis_table("at risk")._layout_of())


# ---- the figure of a table


def test_a_table_draws_the_new_figures():
    curves = study().survival(**TIMES)
    model = ts.model(PEOPLE, kind="logistic", event={"died": 1}, predictors=["age"])
    for table, name in (
        (curves, "survival"), (curves.compare("Placebo"), "survival"),
        (curves.compare("Placebo").subgroups(["sex"]), "forest"), (model, "forest"),
    ):  # fmt: skip
        plot = table.plot()
        assert isinstance(plot, ts.plot.Figure) and plot._spec.name == name


def test_the_figures_of_a_study_have_the_names_of_the_functions():
    plots = study().plot
    assert {"survival", "boxplot", "flow", "profile"} <= {*dir(plots)}
    assert "forest" not in dir(plots)
    with pytest.raises(AttributeError, match="survival"):
        plots.survivel  # noqa: B018
