"""Models at the edge: a class without subjects, an outcome without a difference,
and one note for outcomes with the same numbers of subjects.

The means are those of ``test_table_model.py``: Placebo 1 2 3 4, Drug 3 5 6 8 9.
"""

from __future__ import annotations

from typing import Any

import pytest
from table_data import only_page, row, stops
from test_table_model import SCORES, shown

import tabsummary as ts

DOSES = {"arm": ["Placebo", "Middle", "Drug"]}
ARM: dict[str, Any] = {"predictors": ["arm"], "reference": {"arm": "Placebo"}}


def linear(data: Any = SCORES, levels: Any = None, **said: Any) -> Any:
    words = {"value": "score", "classes": [], **ARM, **said}
    return ts.table(data, id="id", levels=levels).add_model("linear", **words)


# ---- a class without subjects


def test_an_empty_class_has_its_row() -> None:
    """As in a column of a table: N is 0 and the rest cannot be estimated."""
    table = linear(levels=DOSES, stats=["n", "mean", "estimate", "p-value"])
    page = only_page(table)
    assert [name for name, _ in shown(page)] == ["arm", *DOSES["arm"]]
    assert row(page, "Middle") == ["0", "NE", "NE", "NE"]
    assert row(page, "Drug")[:3] == ["5", "6.2", "3.7"]
    assert row(page, "Placebo")[:3] == ["4", "2.5", "reference"]
    assert "Abbreviation: NE, not estimable." in str(table)


def test_an_empty_class_of_a_logistic_model() -> None:
    table = ts.table(SCORES, id="id", levels=DOSES)
    table = table.add_model("logistic", event={"better": 1}, **ARM)
    assert row(only_page(table), "Middle") == ["0", "0", "NE", "NE"]


def test_a_class_without_a_complete_record_has_its_row() -> None:
    """All weights of Drug are missing, so only the crude model has an estimate."""
    data = SCORES.assign(weight=SCORES["weight"].where(SCORES["arm"] != "Drug"))
    data.loc[data["arm"] == "Placebo", "weight"] = [61.0, 70, 82, 75]
    third = data[data["arm"] == "Placebo"].assign(arm="Middle", score=[2, 3, 5, 4])
    third["id"] = [f"m{i}" for i in range(4)]
    import pandas as pd

    both = pd.concat([data, third])
    both["weight"] = both["weight"] + [0.5 * i for i in range(len(both))]
    made = linear(both, DOSES, predictors=["arm", "weight"], stats=["n", "estimate"],
                  estimates=["crude", "adjusted"])  # fmt: skip
    assert row(only_page(made), "Drug") == ["5", "3.7", "0", "NE"]


def test_a_class_that_nobody_listed_has_no_row() -> None:
    names = [name for name, _ in shown(only_page(linear()))]
    assert names == ["arm", "Drug", "Placebo"]


def test_an_empty_class_beside_an_interaction() -> None:
    made = linear(
        levels=DOSES, predictors=["arm*sex"], stats=["n", "estimate"],
        reference={"arm": "Placebo", "sex": "F"},
    )  # fmt: skip
    assert row(only_page(made), "Middle") == ["0", "NE"]


# ---- an outcome without a difference


@pytest.mark.parametrize("value", [3.0, 3.1, 1e6 + 0.1, 0.0])
def test_a_constant_outcome_has_the_effect_0(value: float) -> None:
    """Every difference and every slope is 0, and not what is left of rounding."""
    data = SCORES.assign(score=value, age=[51.3, 62.1, 70.7, 55, 63.9, 74, 48, 66, 59])
    made = linear(data, predictors=["arm", "age"], stats=["mean", "estimate"])
    found = made.numbers
    assert {*found[found["statistic"] == "difference"]["value"]} == {0.0}
    assert row(only_page(made), "age")[-1].strip("0") in (".", "")
    means = found[found["statistic"] == "mean"]["value"]
    assert [*means] == pytest.approx([value, value])


def test_an_exact_fit_has_no_noise_beside_its_slope() -> None:
    data = SCORES.assign(age=[51.3, 62.1, 70.7, 55, 63.9, 74, 48, 66, 59])
    data = data.assign(score=2 * data["age"], base=[3, 1, 4, 1, 5, 9, 2, 6, 5.5])
    found = linear(data, predictors=["arm", "base", "age"]).numbers
    found = found[found["statistic"] == "difference"].set_index("column")["value"]
    assert (found["base"], found["arm"]) == (0.0, 0.0)
    assert found["age"] == pytest.approx(2)


# ---- one note for outcomes with the same numbers


def outcomes(*names: str, **lost: int) -> Any:
    """``lost``: the first subjects without a value of this outcome."""
    data = SCORES.assign(**{n: SCORES["score"] * (i + 1) for i, n in enumerate(names)})
    for name, count in lost.items():
        data[name] = data[name].where([i >= count for i in range(len(data))])
    return data


def notes_of(table: Any) -> list[str]:
    return [n for n in only_page(table).notes if "subjects" in n]


def test_models_beside_each_other_have_one_note() -> None:
    """weight has no value for one subject."""
    made = linear(
        outcomes("a", "b", "c", "d", d=1), value=["a", "b", "c", "d"],
        predictors={"One": ["arm"], "Two": ["arm", "weight"]}, stats="estimate",
    )  # fmt: skip
    first, second = notes_of(made)
    assert first == (
        "The models (a, b and c) do not have the same subjects: One 9, Two 8, of 9 "
        "subjects. Missing values: weight (1)."
    )
    assert second.startswith("The models (d) do not have the same subjects: One 8, Two")
    assert only_page(made).notes[:2] == [first, second]  # the method comes after them


def test_one_model_for_each_outcome_has_one_note() -> None:
    made = linear(outcomes("a", "b", "c"), value=["a", "b", "c"], stats="estimate",
                  predictors=["arm", "weight"])  # fmt: skip
    assert notes_of(made) == [
        "Models (a, b and c): 8 of 9 subjects each. Missing values: weight (1)."
    ]


def test_many_outcomes_are_not_all_named() -> None:
    names = [f"v{i}" for i in range(14)]
    made = linear(outcomes(*names), value=names, predictors=["arm", "weight"],
                  stats="estimate")  # fmt: skip
    (note,) = notes_of(made)
    assert note.startswith("Models (v0, v1, ") and "v9 and 4 others): 8 of 9" in note


# ---- words


def test_the_example_names_yes() -> None:
    data = SCORES.assign(answer=["N", "U", "Y"] * 3)
    table = ts.table(data, id="id")
    stops(lambda: table.add_model("logistic", event="answer", **ARM),
          r"event=\{'answer': 'Y'\}")  # fmt: skip


def test_the_place_of_an_interaction_has_no_increase() -> None:
    """0 tens are 0 years."""
    data = SCORES.assign(age=[51.3, 62.1, 70.7, 55, 63.9, 74, 48, 66, 59])
    made = linear(data, predictors=["age*weight"], reference=None, stats="estimate",
                  per={"age": 10, "weight": 5})  # fmt: skip
    assert [name for name, _ in shown(only_page(made))] == [
        "age, per 10, if weight is 0", "weight, per 5, if age is 0",
        "age, per 10 * weight, per 5",
    ]  # fmt: skip
