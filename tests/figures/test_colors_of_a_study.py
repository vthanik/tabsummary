"""``.plot_theme(colors={"Placebo": "gray"})``: a treatment has one color in a study."""

from __future__ import annotations

from types import SimpleNamespace as Look
from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

R = np.random.default_rng(3)
N = 120
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": R.choice(["5 mg", "10 mg", "Placebo"], N),
        "sex": R.choice(["Women", "Men"], N),
        "age": R.normal(60, 9, N).round(1),
        "months": R.exponential(10, N).round(1),
        "died": R.integers(0, 2, N),
        "best": R.normal(-10, 30, N).round(1),
    }
)
TIMES: dict[str, Any] = {"time": "months", "event": {"died": 1}}
OURS = {"Placebo": "gray", "5 mg": "orange", "10 mg": "#1D4E9E"}


def study(**words: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", **{"by": "arm", **words})


def colors(plot: Any) -> dict[str, str]:
    looks = plot._looks()
    return {
        m.group: looks.look(m.part, m.group, own=m.own)["color"]
        for m in plot._spec.panels[0].marks
        if m.part in ("lines", "boxes", "bars")
    }


@pytest.mark.parametrize(
    "draw",
    [
        lambda s: s.plot.survival(**TIMES),
        lambda s: s.plot.boxplot("age"),
        lambda s: s.plot.ecdf("age"),
        lambda s: s.plot.waterfall("best"),
        lambda s: s.plot.boxplot("age", pages="sex")._pages()[1],
        lambda s: s.plot.boxplot(["age", "best"]),
    ],
    ids=["survival", "boxplot", "ecdf", "waterfall", "page", "columns"],
)
def test_each_figure_has_the_colors_of_the_treatments(draw: Any) -> None:
    assert colors(draw(study().plot_theme(colors=OURS))) == OURS


def test_a_treatment_that_is_not_named_keeps_its_color() -> None:
    before = colors(study().plot.boxplot("age"))
    after = colors(study().plot_theme(colors={"Placebo": "red"}).plot.boxplot("age"))
    assert after == {**before, "Placebo": "red"}


def test_a_figure_skips_a_treatment_that_it_does_not_have() -> None:
    themed = study().plot_theme(colors=OURS)
    some = themed.plot.boxplot("age", levels={"arm": ["Placebo", "5 mg"]})
    assert colors(some) == {"Placebo": "gray", "5 mg": "orange"}
    by_sex = themed.plot.boxplot("age", by="sex")
    assert colors(by_sex) == colors(study().plot.boxplot("age", by="sex"))
    by_sex._layout_of()


def test_what_the_figure_says_wins() -> None:
    plot = study().plot_theme(colors=OURS).plot.boxplot("age")
    assert colors(plot.group("Placebo", color="red"))["Placebo"] == "red"
    every = ["#111111", "#222222", "#333333"]
    assert [*colors(plot.groups(colors=every)).values()] == every


def test_a_theme_of_one_figure_keeps_the_colors_of_the_treatments() -> None:
    plot = study().plot_theme(colors=OURS).plot.boxplot("age")
    assert colors(plot.theme("journal")) == OURS
    every = ["#111111", "#222222", "#333333"]
    assert [*colors(plot.theme(Look(colors=every))).values()] == every


def test_a_theme_and_the_colors_stand_together_in_any_order() -> None:
    at_once = study().plot_theme("journal", colors=OURS)
    for themed in (
        at_once,
        study().plot_theme("journal").plot_theme(colors=OURS),
        study().plot_theme(colors=OURS).plot_theme("journal"),
    ):
        plot = themed.plot.boxplot("age")
        assert colors(plot) == OURS
        assert plot._looks().base().names[0] == "Times New Roman"


def test_the_colors_stand_above_the_list_of_a_theme() -> None:
    look = Look(colors=["#111111", "#222222", "#333333"])
    plot = study().plot_theme(look, colors={"Placebo": "gray"}).plot.boxplot("age")
    assert colors(plot)["Placebo"] == "gray"


def test_two_variables_name_both_values() -> None:
    both = study(by=["arm", "sex"]).plot_theme(colors={"Placebo, Men": "gray"})
    assert colors(both.plot.boxplot("age"))["Placebo, Men"] == "gray"


def test_a_figure_whose_colors_mean_something_else_keeps_them() -> None:
    themed, plain = study().plot_theme(colors=OURS), study()

    def forest(of: Any) -> Any:
        table = of.table(subgroups="sex").add_survival(**TIMES, time_unit="months")
        table = table.add_comparison("hazard ratio (ci)", reference="Placebo")
        return ts.plot.forest(table)

    assert forest(themed)._repr_png_() == forest(plain)._repr_png_()


@pytest.mark.parametrize(
    ("said", "says"),
    [
        ({"Placebo ": "gray"}, r"no treatment 'Placebo '.*Did you mean 'Placebo'\?"),
        ({"Placbo": "gray"}, r"no treatment 'Placbo'.*Did you mean 'Placebo'\?"),
        ({"Placebo": "grey-ish"}, r"'grey-ish' is not a color"),
        ({}, r"journal"),
    ],
)
def test_a_wrong_color_or_treatment_stops_at_once(said: Any, says: str) -> None:
    with pytest.raises(InputError, match=rf"plot_theme\(\): .*(?:{says})"):
        study().plot_theme(colors=said)


def test_a_list_of_colors_says_how_to_write_them() -> None:
    with pytest.raises(InputError, match=r'colors=\{"[^"]+": "gray"\}, not'):
        study().plot_theme(colors=["gray"])


def test_subjects_without_groups_have_no_treatment() -> None:
    with pytest.raises(InputError, match=r"plot_theme\(\): .*by="):
        study(by=None).plot_theme(colors={"Placebo": "gray"})


def test_a_second_call_changes_only_what_it_names() -> None:
    twice = study().plot_theme(colors=OURS).plot_theme(colors={"Placebo": "red"})
    assert colors(twice.plot.boxplot("age")) == OURS | {"Placebo": "red"}
