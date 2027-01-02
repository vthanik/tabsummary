"""A treatment that stands only inside a class, like "Any dose": a note names it.

All expected numbers are counted by hand.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

# 10 subjects on placebo, 12 on 5 mg, and 18 on a dose that came later.
DOSES = pd.DataFrame(
    {
        "id": range(40),
        "arm": ["Placebo"] * 10 + ["5 mg"] * 12 + ["160 mg"] * 18,
        "age": [60, 70, 80, 90] * 10,
        "grade": [1, 2, 3, 4, 5] * 8,
        "day": [float(3 + i % 17) for i in range(40)],
        "died": [i % 3 == 0 for i in range(40)],
    }
)
RESULTS = pd.concat([DOSES.drop(columns="arm").assign(visit=v) for v in (1, 2)])
ANY = {"Placebo": "Placebo", "5 mg": "5 mg", "Any dose": "!=Placebo"}
LOST = "Not shown: 18 subjects with another value of arm (160 mg)."


def boxplot(**words: Any) -> Any:
    return ts.plot.boxplot(DOSES, "age", id="id", **words)


def survival(**words: Any) -> Any:
    event: Any = {"time": "day", "time_unit": "days", "event": {"died": True}}
    return ts.plot.survival(DOSES, id="id", **event, **words)


def bars(**words: Any) -> Any:
    return ts.plot.bars(DOSES, "grade", id="id", **words)


FIGURES = [boxplot, survival, bars]


def not_shown(plot: Any) -> list[str]:
    return [one for one in plot._spec.notes if one.startswith("Not shown")]


@pytest.mark.parametrize("word", ["by", "panels"])
@pytest.mark.parametrize("figure", FIGURES)
def test_a_treatment_that_only_any_dose_holds_is_named(figure: Any, word: str) -> None:
    assert not_shown(figure(**{word: "arm"}, levels={"arm": ANY})) == [LOST]


def test_categories_name_it_too() -> None:
    plot = ts.plot.bars(DOSES, "arm", id="id", levels={"arm": ANY})
    assert not_shown(plot) == [LOST]


def test_the_figure_of_a_study_names_it_once() -> None:
    study = ts.subject_data(DOSES, id="id", by="arm", levels={"arm": ANY})
    assert not_shown(study.plot.boxplot("age")) == [LOST]
    later = study.plot.means(RESULTS, "age", x="visit")
    assert not_shown(later) == [LOST]


def test_panels_from_the_subjects_count_subjects() -> None:
    study = ts.subject_data(DOSES, id="id", levels={"arm": ANY})
    plot = study.plot.means(RESULTS, "age", x="visit", panels="arm")
    assert [one for one in not_shown(plot) if "160 mg" in one] == [LOST]


@pytest.mark.parametrize("word", ["by", "panels"])
@pytest.mark.parametrize("figure", FIGURES)
@pytest.mark.parametrize(
    ("name", "levels"),
    [
        ("arm", {**ANY, "160 mg": "160 mg"}),
        ("arm", {"Placebo": "Placebo", "Any dose": "!=Placebo"}),
        ("arm", ["Placebo", "5 mg", "160 mg"]),
    ],
)
def test_classes_that_are_broad_on_purpose_need_no_note(
    figure: Any, word: str, name: str, levels: Any
) -> None:
    assert not_shown(figure(**{word: name}, levels={name: levels})) == []
