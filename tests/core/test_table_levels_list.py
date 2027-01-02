"""``levels={"arm": ["5 mg", {"Any dose": "!=Placebo"}]}``: a list with a class.

It means the same as one dictionary with the texts of the values. All expected numbers
are counted by hand.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd
import pytest
from table_data import content, n_of, only_page, order, stops

import tabsummary as ts

DOSES = pd.DataFrame(
    {
        "id": range(40),
        "arm": ["Placebo"] * 10 + ["5 mg"] * 12 + ["160 mg"] * 18,
        "dose": [0] * 10 + [5] * 12 + [160] * 18,
        "sick": ["Y", "N"] * 20,
    }
)
LIST = ["Placebo", "5 mg", "160 mg", {"Any dose": "!=Placebo"}]
SAME = {
    "Placebo": "Placebo", "5 mg": "5 mg", "160 mg": "160 mg", "Any dose": "!=Placebo"
}  # fmt: skip


def beside(levels: Any) -> Any:
    made = ts.table(DOSES, id="id", columns="arm", levels={"arm": levels})
    return made.add_count("sick")


def below(levels: Any) -> Any:
    return ts.table(DOSES, id="id", levels={"arm": levels}).add_count("arm")


def sections(levels: Any) -> Any:
    made = ts.table(DOSES, id="id", row_groups="arm", levels={"arm": levels})
    return made.add_count("sick")


def of_study(levels: Any) -> Any:
    study = ts.subject_data(DOSES, id="id", by="arm", levels={"arm": levels})
    return study.table().add_count("sick")


PLACES = [beside, below, sections, of_study]


@pytest.mark.parametrize("show", PLACES)
def test_a_class_in_a_list_is_the_same_as_one_dictionary(
    show: Callable[[Any], Any],
) -> None:
    assert content(show(LIST)) == content(show(SAME))


def test_the_class_stands_behind_the_single_doses_with_its_subjects() -> None:
    page = only_page(beside(LIST))
    assert n_of(page) == {"Placebo": 10, "5 mg": 12, "160 mg": 18, "Any dose": 30}
    assert [*n_of(page)] == ["Placebo", "5 mg", "160 mg", "Any dose"]
    assert not page.notes


def test_the_class_can_stand_first_and_hold_several_texts() -> None:
    page = only_page(below([{"Any dose": "!=Placebo", "Low": "5 mg"}, "Placebo"]))
    assert order(page, "Any dose", "Low", "Placebo") == ["Any dose", "Low", "Placebo"]


def test_a_new_dose_is_named_here_too() -> None:
    page = only_page(beside(["Placebo", "5 mg", {"Any dose": "!=Placebo"}]))
    said = "No column or row of their own: 18 subjects with another value of arm"
    assert [*page.notes] == [f"{said} (160 mg)."]


def test_numbers_and_the_empty_value_keep_their_texts() -> None:
    data = DOSES.assign(dose=DOSES["dose"].where(DOSES["id"] > 1))
    made = ts.table(data, id="id", levels={"dose": [0, 5, 160, None, {"Any": ">0"}]})
    page = only_page(made.add_count("dose"))
    assert [(a.strip(), *b) for a, b in page.rows if any(b)] == [
        ("0", "8 (20.0)"), ("5", "12 (30.0)"), ("160", "18 (45.0)"),
        ("Missing", "2 (5.0)"), ("Any", "30 (75.0)"),
    ]  # fmt: skip


def test_a_condition_may_name_a_value_of_the_class_that_nobody_has() -> None:
    made = ts.table(
        DOSES, id="id", levels={"arm": ["Placebo", {"Any dose": ["5 mg", "400 mg"]}]}
    )
    page = only_page(made.add_count(rows="Highest dose", where={"arm": "400 mg"}))
    assert [b for _, b in page.rows] == [["0"]]


def test_a_figure_takes_the_same_groups() -> None:
    data = DOSES.assign(time=range(1, 41), died=[1, 0] * 20)
    both = [
        ts.plot.survival(
            data, time="time", event={"died": 1}, by="arm", levels={"arm": said}
        ).numbers
        for said in (LIST, SAME)
    ]
    pd.testing.assert_frame_equal(*both)
    assert "Any dose" in both[0].to_string()


@pytest.mark.parametrize("show", PLACES)
def test_a_class_without_a_text_stops(show: Callable[[Any], Any]) -> None:
    stops(
        lambda: show(["Placebo", ["5 mg", "160 mg"]]),
        "needs a text",
        r'\{"<your text>": \[\'5 mg\', \'160 mg\'\]\}',
    )


def test_the_same_text_twice_stops() -> None:
    stops(lambda: below(["5 mg", {"5 mg": "!=Placebo"}]), "'5 mg' is listed twice")


def test_a_dictionary_inside_a_dictionary_stops() -> None:
    stops(
        lambda: below({"Any dose": {"arm": "!=Placebo"}}),
        "'Any dose' of arm",
        "not a dictionary",
    )


def test_a_figure_knows_the_values_of_a_class_in_a_list() -> None:
    """A condition on a value that only the class names is no mistake."""
    data = DOSES.assign(time=range(1, 41), died=[1, 0] * 20)

    def figure(*more: str) -> Any:
        levels = {"arm": ["Placebo", {"Any dose": ["5 mg", *more]}]}
        where = {"arm": ["Placebo", "400 mg"]}
        return ts.plot.survival(
            data, time="time", event={"died": 1}, where=where, levels=levels
        )

    assert figure("400 mg").numbers["at_risk"].iloc[0] == 10
    with pytest.raises(ts.InputError, match="arm never holds '400 mg'"):
        figure("160 mg")


def test_a_note_and_a_warning_read_a_list_like_a_dictionary() -> None:
    """The name of the class in a condition, and a class that is every number."""
    for levels in (LIST, SAME):
        made = ts.table(DOSES, id="id", levels={"arm": levels})
        made = made.add_count(
            "sick", where={"arm": "!=Placebo"}, denominator="with_value"
        )
        said = "Percentages: 100 % is the subjects with a value (arm: Any dose)."
        assert said in only_page(made).notes
    levels = {"dose": [0, {"Any": [">=39", "<=40"]}]}
    with pytest.warns(UserWarning, match="one or the other"):
        ts.plot.bars(DOSES, "dose", id="id", levels=levels)
