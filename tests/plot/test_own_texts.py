"""``texts=`` changes every text of a figure, and the page is made for the new ones."""

from __future__ import annotations

import pandas as pd
import pytest
from reading import check_readable, words
from test_line_types import DRAW, EVENTS, PEOPLE

import tabsummary as ts
from tabsummary import InputError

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
    plot = DRAW["roc"](texts={"A": LONG})
    check_readable(plot)
    assert (
        plot.pages[0].get_size_inches()[0] > DRAW["roc"]().pages[0].get_size_inches()[0]
    )


def test_part_of_a_text_and_a_note() -> None:
    plot = DRAW["pairs"](texts={"Pearson": "Linear"})
    assert "Linear correlation" in everything(plot)
    assert "Pearson" not in everything(plot)
    (note,) = (n for n in DRAW["pairs"]().notes if n.startswith("r = "))
    assert note not in DRAW["pairs"](texts={note: None}).notes


def test_a_text_that_is_not_there() -> None:
    with pytest.raises(InputError, match="Did you mean 'Subjects in the set'"):
        upset(texts={"Subjects in a set": "Patients"})


def test_two_names_cannot_change_places() -> None:
    with pytest.raises(InputError, match="levels="):
        DRAW["bland_altman"](texts={"A": "B", "B": "A"})


def test_a_real_minus_is_found_by_the_one_of_the_keyboard() -> None:
    data = pd.DataFrame({"first": [10, 50, 30], "second": [50, 40, 0]})
    plot = ts.plot.bland_altman(
        data, "first", "second", y_lines={-30: "-30%"}, texts={"-30%": "Response"}
    )
    assert "Response" in everything(plot)
