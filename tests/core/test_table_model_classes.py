"""Which predictors are categories: text always, a number only with ``classes=``.

The means are those of ``test_table_model.py``: Placebo 1 2 3 4, Drug 3 5 6 8 9.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from table_data import SUBJECTS, only_page, row, stops

import tabsummary as ts

DATA = SUBJECTS[SUBJECTS["safe"] == "Y"].assign(
    score=[1, 2, 3, 4, 3, 5, 6, 8, 9],
    crp=["1", "12,5", "<0.5", "4", "3", "5", "6", "8", "9"],
    site=["701", "701", "702", "702", "701", "701", "702", "702", "702"],
    stage=["<65", ">=65"] * 4 + ["<65"],
    grade=["0", "1+", "2+", "3+", "0", "1+", "2+", "3+", "0"],
    ecog=[0, 1, 0, 1, 0, 1, 0, 1, 0],
    ill=[True, False] * 4 + [True],
)


def model(data: Any = DATA, levels: Any = None, **said: Any) -> Any:
    words = {"value": "score", "stats": "estimate", **said}
    return ts.table(data, id="id", levels=levels).add_model("linear", **words)


@pytest.mark.parametrize("data", [DATA, pl.from_pandas(DATA)], ids=["pandas", "polars"])
def test_a_text_is_used_as_categories_by_itself(data: Any) -> None:
    page = only_page(model(data, predictors="arm", reference={"arm": "Placebo"}))
    assert row(page, "Drug") == ["3.7"]  # 6.2 - 2.5
    assert row(page, "Placebo") == ["reference"]


def test_the_word_is_not_wrong_for_a_text() -> None:
    said = {"predictors": "arm", "reference": {"arm": "Placebo"}}
    assert str(model(**said)) == str(model(**said, classes=["arm"]))


@pytest.mark.parametrize("name", ["stage", "grade", "ill"])
def test_limits_and_grades_are_categories(name: str) -> None:
    home = {"stage": "<65", "grade": "0", "ill": False}[name]
    page = only_page(model(predictors=name, reference={name: home}))
    assert ["reference"] in [cells for _, cells in page.rows]


def test_numbers_as_text_stop_and_name_what_is_no_number() -> None:
    stops(lambda: model(predictors="crp", reference={"crp": "1"}),
          "crp is text, but nearly all its values are numbers", "'12,5'", "'<0.5'",
          r"classes=\['crp'\]")  # fmt: skip


def test_numbers_as_text_stop_also_if_they_do_not_print() -> None:
    stops(lambda: model(predictors=["arm", "crp"], reference={"arm": "Placebo"},
                        show="arm"), "crp", "'12,5'")  # fmt: skip


def test_codes_as_text_are_asked_for_once() -> None:
    said = {"predictors": "site", "reference": {"site": "701"}}
    stops(lambda: model(**said), "site is text", "'701' and '702'",
          r"classes=\['site'\]")  # fmt: skip
    # 701: 1 2 3 5, 702: 3 4 6 8 9: 6.0 - 2.75, and a half goes up
    assert row(only_page(model(**said, classes="site")), "702") == ["3.3"]


def test_only_the_values_of_the_table_count() -> None:
    data = DATA.assign(crp=["1", "2", "<0.5", "4", *["low", "high"] * 2, "low"])
    study = ts.subject_data(data, id="id", where={"arm": "Drug"})
    made = study.table().add_model(
        "linear", value="score", predictors="crp", reference={"crp": "low"}
    )
    # low: 3 6 9, high: 5 8
    assert row(only_page(made), "high")[1].startswith("0.5 (")


def test_a_number_with_few_values_is_still_asked_for() -> None:
    said = {"predictors": ["arm", "ecog"], "reference": {"arm": "Placebo"}}
    stops(lambda: model(**said), "ecog has only 2 different whole numbers",
          r"classes=\['ecog'\]", r"classes=\[\]")  # fmt: skip
    assert row(only_page(model(**said, classes=[])), "Placebo") == ["reference"]
    stops(lambda: model(**said, classes=["ecog"]), "reference=", "'ecog'")


def test_a_number_with_a_reference_needs_the_word() -> None:
    stops(lambda: model(predictors="ecog", reference={"ecog": 0}),
          "ecog has a reference", r"classes=\['ecog'\]")  # fmt: skip


# ---- the reference


@pytest.mark.parametrize("order", [["Placebo", "Drug"], ["Drug", "Placebo"]])
def test_the_order_of_levels_never_chooses_the_reference(order: list[str]) -> None:
    levels = {"arm": order}
    page = only_page(model(None or DATA, levels, predictors="arm",
                           reference={"arm": "Placebo"}))  # fmt: skip
    assert row(page, "Drug") == ["3.7"]
    stops(lambda: model(DATA, levels, predictors="arm"), "reference=", "arm")


def test_all_missing_references_are_named_at_once() -> None:
    stops(lambda: model(predictors=["arm", "sex", "weight"]), "arm and sex need",
          r"reference=\{'arm': 'Drug', 'sex': 'F'\}")  # fmt: skip


def test_the_other_side_of_an_interaction_needs_its_reference() -> None:
    """The rows of arm hold for one sex. Without a word, its place in the list says
    for which one."""
    said = {"predictors": ["arm*sex"], "show": "arm", "reference": {"arm": "Placebo"}}
    stops(lambda: model(**said), "reference=", "'sex'")
    said["reference"] = {"arm": "Placebo", "sex": "M"}
    for order in (["F", "M"], ["M", "F"]):
        page = only_page(model(DATA, {"sex": order}, **said))
        assert page.rows[0][0] == "arm, if sex is M"
        assert row(page, "Drug") == ["5.0"]  # men: 3 4 and 8 9


def test_the_reference_prints_beside_a_p_value_alone() -> None:
    said = {"predictors": "arm", "reference": {"arm": "Placebo"}}
    page = only_page(model(**said, stats=["n", "p-value"]))
    assert row(page, "Placebo") == ["4", "reference"]


def test_the_visits_of_a_model_need_a_reference_if_they_print() -> None:
    data = pd.concat([DATA.assign(visit=f"Week {i}") for i in (1, 2)])
    table = ts.table(data, id="id")
    said = {"value": "score", "time": "visit", "predictors": ["arm", "visit"]}
    stops(lambda: table.add_model("mmrm", **said, reference={"arm": "Placebo"}),
          "reference=", "'visit'")  # fmt: skip


def notes(table: Any) -> list[str]:
    return [text for page in table.pages for text in page.notes]


def test_m_and_lower_m_are_two_classes_of_a_model() -> None:
    """The table says it, as it does for a row or a column."""
    data = DATA.assign(sex=["F", "F", "M", "m", "F", "F", "F", "M", "m"])
    said = {"predictors": ["arm", "sex"], "reference": {"arm": "Placebo", "sex": "F"}}
    note = 'sex: "M" and "m" count as different values.'
    table = model(data, **said)
    assert notes(table).count(note) == 1
    words = {"value": "score", "stats": "estimate", **said}
    assert notes(table.add_model("linear", **words)).count(note) == 1
    listed = model(data, {"sex": ["F", "M", "m"]}, **said)
    assert note not in notes(listed)
