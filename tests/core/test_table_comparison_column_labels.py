"""``.column_headers({"difference (ci)": "Difference (95% CI)"})``.

The word of the step names its columns, and nobody has to write the printed label.
"""

from __future__ import annotations

from typing import Any

import pytest
from table_data import SUBJECTS, stops
from test_table_comparison_references import TWO, means

import tabsummary as ts


def above(table: Any) -> list[list[str]]:
    """The lines of the label of each column that the report prints, without N."""
    told = table.__tabreport__()
    labels: dict[str, Any] = {}

    def read(said: Any, over: tuple[str, ...]) -> None:
        for name, new in said.items():
            if isinstance(new, dict):
                read(new, (*over, name))
            else:
                labels[name] = [*over, *new.split("\n")]

    for name, args, words in (*told["own_steps"], *told["steps"]):
        if name == "column_headers" and (new := args or words.get("headers")):
            read(new[0] if args else new, ())
    return [*labels.values()]


WORDS = ("difference (ci)", "p-value")
NEW = {"difference (ci)": "Difference (95% CI)", "p-value": "P"}


def test_one_pair_has_the_text_alone() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo", groups="10 mg")
    assert above(table.column_headers(NEW))[-2:] == [["Difference (95% CI)"], ["P"]]
    assert "Difference (95% CI)" in str(table.column_headers(NEW))


def test_several_pairs_keep_their_treatments() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo").column_headers(NEW)
    assert above(table)[-4:] == [
        ["5 mg", "minus Placebo", "Difference (95% CI)"], ["P"],
        ["10 mg", "minus Placebo", "Difference (95% CI)"], ["P"],
    ]  # fmt: skip
    table = means().add_comparison(*WORDS, reference=TWO).column_headers(NEW)
    assert above(table)[-2:] == [
        ["10 mg", "minus 5 mg", "Difference (95% CI)"], ["10 mg", "against 5 mg", "P"]
    ]  # fmt: skip


def test_two_steps_with_one_pair_each() -> None:
    table = means().add_comparison(
        "difference (ci)", reference="Placebo", groups="5 mg"
    )
    table = table.add_comparison("difference (ci)", reference="Placebo", groups="10 mg")
    table = table.column_headers({"difference (ci)": "Difference (95% CI)"})
    assert above(table)[-2:] == [
        ["5 mg", "minus Placebo", "Difference (95% CI)"],
        ["10 mg", "minus Placebo", "Difference (95% CI)"],
    ]  # fmt: skip


def test_below_another_label() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo", groups="10 mg")
    for said in (
        {"10 mg and placebo": NEW},
        {"10 mg and placebo": {"difference (ci)": "Difference (95% CI)"}},
    ):
        found = above(table.column_headers(said))
        assert ["10 mg and placebo", "Difference (95% CI)"] in found
    page = str(table.column_headers({"Results": [*WORDS]}))
    assert "Results" in page


def test_the_printed_label_still_works() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo", groups="10 mg")
    old = "10 mg\nminus Placebo\n(95% CI)"
    assert above(table.column_headers({old: "D"}))[-2:] == [
        ["D"], ["10 mg", "against Placebo", "p-value"]
    ]  # fmt: skip


def test_explain_knows_the_new_label() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo", groups="10 mg")
    table = table.column_headers(NEW)
    assert "Compares 10 mg with Placebo" in str(
        table.explain("score", "Difference (95% CI)")
    )


def test_a_word_that_was_not_asked_stops() -> None:
    table = means().add_comparison("p-value", reference="Placebo")
    stops(
        lambda: str(table.column_headers({"risk ratio (ci)": "RR"})),
        "no column 'risk ratio",
    )


def test_a_label_for_one_column_wins_over_the_word() -> None:
    """The full name is the more exact one, in any order."""
    table = means().add_comparison("difference (ci)", reference="Placebo")
    one = {"5 mg\nminus Placebo\n(95% CI)": "Low dose"}
    word = {"difference (ci)": "D"}
    for said in ({**one, **word}, {**word, **one}):
        assert above(table.column_headers(said))[-2:] == [
            ["Low dose"], ["10 mg", "minus Placebo", "D"]
        ]  # fmt: skip


# ---- messages


@pytest.mark.parametrize(
    "wrong", ["difference (ci)", "difference (95% ci)", "diference (90% ci)"]
)
def test_the_word_of_the_step_is_suggested(wrong: str) -> None:
    table = means().add_comparison("difference (90% ci)", reference="Placebo")
    meant = r"Did you mean 'difference \(90% ci\)'"
    alone = table.column_headers({wrong: "D"})
    stops(lambda: str(alone), f"no column '{wrong[:5]}", meant)
    stops(lambda: str(table.column_headers({"Results": [wrong]})), meant)
    stops(lambda: str(table.column_headers({"Results": {wrong: "D"}})), meant)


@pytest.mark.parametrize("step", ["cells", "add_footnote", "borders"])
def test_the_word_is_suggested_for_the_look(step: str) -> None:
    table = means().add_comparison("difference (90% ci)", reference="Placebo")
    args = {"add_footnote": ["A note."], "borders": ["left"]}.get(step, [])
    look = {"cells": {"bold": True}}.get(step, {})
    stops(
        lambda: str(getattr(table, step)(*args, columns="difference (ci)", **look)),
        f"{step}\\(\\)", r"Did you mean 'difference \(90% ci\)'",
    )  # fmt: skip


def test_the_known_columns_are_those_of_the_user() -> None:
    table = means().add_comparison("difference (90% ci)", reference="Placebo")
    with pytest.raises(ts.InputError) as found:
        str(table.column_headers({"xyz": "D"}))
    said = str(found.value)
    assert "'difference (90% ci)'" in said and "'10 mg'" in said
    assert "'indent'" not in said and "'kind'" not in said


# ---- every step with columns


def marked(table: Any, **said: Any) -> int:
    """How many columns get the mark of a note."""
    return str(table.add_footnote("See there.", **said)).count("\u1d43") - 1


def test_a_footnote_knows_the_word() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo")
    assert marked(table, columns="difference (ci)") == 2
    assert marked(table, columns="p-value") == 2
    assert marked(table, columns=["p-value", "difference (ci)", "5 mg"]) == 5
    renamed = table.column_headers(NEW)
    assert marked(renamed, columns="difference (ci)") == 2


def test_the_look_of_cells_knows_the_word() -> None:
    table = means().add_comparison(*WORDS, reference="Placebo")
    for made in (
        table.cells(columns="difference (ci)", bold=True),
        table.borders("left", columns="difference (ci)"),
    ):
        ((*_, words),) = made.__tabreport__()["steps"]
        assert words["columns"] == [
            "5 mg\nminus Placebo\n(95% CI)", "10 mg\nminus Placebo\n(95% CI)"
        ]  # fmt: skip
        assert str(made)


# ---- a text of the user comes before a word


def test_a_treatment_with_the_name_of_a_word() -> None:
    data = SUBJECTS[SUBJECTS["safe"] == "Y"]
    data = data.assign(arm=data["arm"].replace("Drug", "difference (ci)"))
    table = ts.table(data, id="id", columns="arm").add_summary("weight", stats="mean")
    table = table.add_comparison("difference (ci)", reference="Placebo")
    labels = above(table.column_headers({"difference (ci)": "New drug"}))
    assert labels == [
        ["New drug"], ["Placebo"], ["difference (ci)", "minus Placebo", "(95% CI)"]
    ]  # fmt: skip
