"""``.column_labels({"odds ratio (ci)": "OR (95% CI)"})`` after ``.add_model()``."""

from __future__ import annotations

from typing import Any

import pytest
from table_data import only_page
from test_table_comparison_column_labels import above
from test_table_model import BETTER, SAID, SCORES, linear, plain

import tabsummary as ts

BOTH = ["crude", "adjusted"]


def logistic(**said: Any) -> Any:
    return plain().add_model("logistic", **{**BETTER, **said})


@pytest.mark.parametrize(
    ("table", "word"),
    [
        (linear(), "difference (ci)"),
        (linear(), "estimate (ci)"),
        (logistic(), "odds ratio (ci)"),
        (logistic(stats=["odds ratio (ci)"]), "odds ratio (ci)"),
        (logistic(stats=["events", "estimate"]), "estimate"),
    ],
)
def test_the_word_of_the_step_names_its_column(table: Any, word: str) -> None:
    assert ["New"] in above(table.column_labels({word: "New"}))
    assert "New" in str(table.column_labels({word: "New"}))


def test_the_other_columns_keep_their_labels() -> None:
    new = {"difference (ci)": "Change", "p-value": "P", "n": "Subjects"}
    table = linear().column_labels(new)
    assert above(table) == [["Subjects"], ["Change"], ["P"]]


def test_models_beside_each_other_keep_their_names() -> None:
    table = linear(estimates=BOTH, stats="estimate (ci)")
    table = table.column_labels({"difference (ci)": "Change"})
    groups, words = str(table).splitlines()[1:4:2]
    assert (groups.split(), words.split()) == (["Crude", "Adjusted"], ["Change"] * 2)


def test_two_steps_with_other_words_for_the_same_column() -> None:
    table = logistic(stats="odds ratio (ci)").add_model(
        "logistic", **BETTER, stats="estimate (ci)"
    )
    for word in ("odds ratio (ci)", "estimate (ci)"):
        assert above(table.column_labels({word: "OR"})) == [["OR"]]


def test_the_word_also_names_the_column_in_the_numbers() -> None:
    table = linear().column_labels({"difference (ci)": "Change"})
    assert "difference = 3.7" in str(table.explain("Drug", "Change"))


def test_a_word_of_another_model_stops() -> None:
    with pytest.raises(ts.InputError, match="odds ratio"):
        str(plain().add_model("linear", **SAID).column_labels({"odds ratio (ci)": ""}))


# ---- the label above a group of models


def test_the_label_above_the_columns_of_a_model() -> None:
    table = linear(estimates=BOTH, stats=["n", "estimate (ci)"])
    new = {"Crude": "Unadjusted", "estimate (ci)": "Change"}
    for said in ({"Crude": "Unadjusted"}, new):
        groups, words = str(table.column_labels(said)).splitlines()[1:4:2]
        assert groups.split() == ["Unadjusted", "Adjusted"]
    assert words.split() == ["n", "Change"] * 2
    assert "difference = 3.7" in str(
        table.column_labels(new).explain("Drug", "Unadjusted > Change")
    )


def test_the_notes_say_the_new_label_too() -> None:
    """Drug 1 has no weight: the crude model of arm has 9 subjects, the other 8."""
    table = plain().add_model(
        "linear", value="score", predictors=["arm", "weight"], classes=[],
        reference={"arm": "Placebo"}, estimates=BOTH, stats="estimate",
    )  # fmt: skip
    (note,) = [n for n in only_page(table).notes if "same subjects" in n]
    assert "Crude 8 to 9, Adjusted 8" in note
    found = " ".join(str(table.column_labels({"Crude": "Unadjusted"})).split())
    assert "Unadjusted 8 to 9, Adjusted 8" in found and "Crude" not in found


def test_a_model_that_the_user_named() -> None:
    table = plain().add_model(
        "linear", value="score", predictors={"One": ["arm"], "Two": ["arm", "sex"]},
        reference={"arm": "Placebo", "sex": "F"}, stats="estimate",
    )  # fmt: skip
    groups = str(table.column_labels({"Two": "With sex"})).splitlines()[1]
    assert groups.split() == ["One", "With", "sex"]


def test_a_label_above_other_columns() -> None:
    """Not only models: a treatment above its statistics keeps its N."""
    table = ts.table(SCORES, id="id", columns=["arm", ts.STATS])
    table = table.add_summary("score", stats=["mean", "sd"])
    lines = str(table.column_labels({"Drug": "New drug"})).splitlines()
    assert lines[1].split() == ["New", "drug", "Placebo"]
    assert lines[2].split() == ["(N=5)", "(N=4)"]


def test_the_word_marks_the_column_of_each_model() -> None:
    table = linear(estimates=BOTH, stats=["n", "estimate (ci)"])
    made = str(table.add_footnote("See there.", columns="estimate (ci)"))
    assert made.count("\u1d43") == 3
    assert str(table.cells(columns="estimate (ci)", bold=True))
