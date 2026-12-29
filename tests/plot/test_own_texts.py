"""``texts=`` changes every text of a figure, and the page is made for the new ones."""

from __future__ import annotations

import pandas as pd
import pytest
from reading import check_readable, words
from test_line_types import BY, DRAW, EVENTS, PEOPLE

import tabular_summary as ts
from tabular_summary import InputError

LONG = "A name that is much longer than before"


def everything(plot: ts.plot.Figure) -> str:
    return "\n".join([*(w for page in plot.pages for w in words(page)), *plot.notes])


@pytest.mark.parametrize("name", DRAW)
def test_a_group_gets_another_name_in_every_figure(name: str) -> None:
    plot = DRAW[name](texts={"A": "Control"})
    assert "Control" in everything(plot)
    assert "A" not in everything(plot).split("\n")
    check_readable(plot)


def upset(**more: object) -> ts.plot.Figure:
    return ts.plot.upset(EVENTS, "term", id="id", out_of=PEOPLE, **more)


def test_the_label_of_the_sets() -> None:
    assert "Subjects in the set" in everything(upset())
    plot = upset(texts={"Subjects in the set": "Patients with it"})
    assert "Patients with it" in everything(plot)
    assert "Subjects in the set" not in everything(plot)


def test_a_long_name_gets_its_room() -> None:
    plot = DRAW["scatter"](texts={"A": LONG})
    check_readable(plot)
    assert (
        plot.pages[0].get_size_inches()[0]
        > DRAW["scatter"]().pages[0].get_size_inches()[0]
    )


def test_part_of_a_text_and_a_note() -> None:
    plot = DRAW["scatter"](texts={"95% CI": "95% KI", "r = Pearson correlation.": None})
    assert "r (95% KI)" in everything(plot)
    assert "95% CI" not in everything(plot)
    assert not any(note.startswith("r = ") for note in plot.notes)


def test_the_marks_of_an_axis() -> None:
    plot = ts.plot.boxplot(PEOPLE, "x", **BY, texts={"A": "Control"})
    seen = everything(plot).split("\n")
    assert "Control" in seen and "A" not in seen


def test_the_numbers_stay() -> None:
    before, after = DRAW["survival"](), DRAW["survival"](texts={"A": "Control"})
    assert before.numbers.equals(after.numbers)


def test_a_text_that_is_not_there() -> None:
    with pytest.raises(InputError, match="Did you mean 'Subjects in the set'"):
        upset(texts={"Subjects in a set": "Patients"})


def test_two_names_cannot_change_places() -> None:
    with pytest.raises(InputError, match="levels="):
        DRAW["scatter"](texts={"A": "B", "B": "A"})


def test_the_texts_of_the_subjects_reach_their_figures() -> None:
    people = ts.subject_data(PEOPLE, id="id", by="arm").texts(
        {"A": "Control", "Not in this figure": "x"}
    )
    plot = people.plot.survival(time="days", event={"ill": 1})
    assert "Control" in everything(plot)
    table = people.survival(time="days", event={"ill": 1}).compare("A")
    assert "Control" in everything(table.plot())


def test_a_real_minus_is_found_by_the_one_of_the_keyboard() -> None:
    plot = ts.plot.waterfall(
        pd.DataFrame({"id": [1, 2, 3], "best": [-40, 10, 30]}), "best", id="id",
        y_lines={-30: "-30%"}, texts={"-30%": "Response"},
    )  # fmt: skip
    assert "Response" in everything(plot)
