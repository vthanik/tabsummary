"""A value of ``levels=`` that has no row or column of its own.

All expected numbers are counted by hand.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd
import pytest
from table_data import n_of, only_page

import tabsummary as ts

# 10 subjects on placebo, 12 on 5 mg, and 18 on a dose that came later.
DOSES = pd.DataFrame(
    {
        "id": range(40),
        "arm": ["Placebo"] * 10 + ["5 mg"] * 12 + ["160 mg"] * 18,
        "dose": [0] * 10 + [5] * 12 + [160] * 18,
        "grade": [1, 2, 3, 4, 5] * 8,
        "age": [60, 70, 80, 90] * 10,
    }
)
ANY = {"Placebo": "Placebo", "5 mg": "5 mg", "Any dose": "!=Placebo"}
LOST = "No column or row of their own: 18 subjects with another value of arm (160 mg)."


def beside(name: str, levels: Any, data: pd.DataFrame = DOSES) -> Any:
    made = ts.table(data, id="id", columns=name, levels={name: levels})
    return made.add_count(rows="All")


def below(name: str, levels: Any) -> Any:
    return ts.table(DOSES, id="id", levels={name: levels}).add_count(name)


def sections(name: str, levels: Any) -> Any:
    made = ts.table(DOSES, id="id", row_groups=name, levels={name: levels})
    return made.add_count(rows="All")


def of_study(name: str, levels: Any) -> Any:
    study = ts.subject_data(DOSES, id="id", by=name, levels={name: levels})
    return study.table().add_count(rows="All")


PLACES = [beside, below, sections, of_study]


def not_shown(table: Any) -> list[str]:
    starts = ("Not shown", "No column or row")
    return [one for one in only_page(table).notes if one.startswith(starts)]


# ---- a treatment that only a class of several ones holds


@pytest.mark.parametrize("show", PLACES)
def test_a_treatment_that_only_any_dose_holds_is_named(
    show: Callable[[str, Any], Any],
) -> None:
    assert not_shown(show("arm", ANY)) == [LOST]


def test_the_columns_stay_as_they_are() -> None:
    page = only_page(beside("arm", ANY))
    assert n_of(page) == {"Placebo": 10, "5 mg": 12, "Any dose": 30}


@pytest.mark.parametrize(
    "levels",
    [
        {"Placebo": "Placebo", "5 mg": "5 mg", "Any dose": ["5 mg", "160 mg"]},
        {"5 mg": "5 mg", "Any dose": "!=Placebo", "Placebo": "Placebo"},
        {"5 mg": "5 mg", "Any dose": ["!=Placebo", "not missing"], "P": "Placebo"},
        {**ANY, "Any dose": ["5 mg", "160 mg"], "All": ["Placebo", "5 mg", "160 mg"]},
    ],
)
def test_it_does_not_matter_how_the_class_is_written(levels: Any) -> None:
    assert not_shown(beside("arm", levels)) == [LOST]


def test_a_dose_as_a_number_is_named_too() -> None:
    made = beside("dose", {"Placebo": 0, "5 mg": 5, "Any dose": ">0"})
    assert not_shown(made) == [
        "No column or row of their own: 18 subjects with another value of dose (160)."
    ]


def test_it_is_named_while_nobody_has_the_other_dose() -> None:
    early = DOSES[DOSES["arm"] != "5 mg"]
    assert not_shown(beside("arm", ANY, early)) == [LOST]


def test_a_value_in_no_class_and_one_in_a_broad_class_stand_in_one_note() -> None:
    made = beside("arm", {"5 mg": "5 mg", "Any dose": "!=Placebo"})
    assert not_shown(made) == [
        "Not shown: 10 subjects with another value of arm (Placebo). "
        "No column or row of their own: 18 subjects (160 mg)."
    ]


def test_only_the_records_that_count_are_named() -> None:
    """10 of the subjects on 160 mg are 75 or older, and 8 of them come before 38."""
    records = DOSES.assign(given=DOSES["arm"], visit=DOSES["id"])
    study = ts.subject_data(DOSES[["id", "age"]], id="id", where={"age": ">=75"})
    made = study.table(
        records[["id", "given", "visit"]], where={"visit": "<38"},
        levels={"given": ["Placebo", "5 mg", {"Any dose": "!=Placebo"}]},
    )  # fmt: skip
    said = "No column or row of their own: 8 subjects with another value of given"
    assert not_shown(made.add_count("given")) == [f"{said} (160 mg)."]


@pytest.mark.parametrize(
    ("name", "levels"),
    [
        # Each value has a place of its own.
        ("arm", {**ANY, "160 mg": "160 mg"}),
        ("arm", {"Placebo": "Placebo", "Any dose": "!=Placebo"}),
        ("arm", ["Placebo", "5 mg", "160 mg"]),
        # "Of which": each class is a part of the one before.
        ("grade", {"Any grade": ">=1", "Grade 3 or higher": ">=3"}),
        ("grade", {"Any grade": ">=1", "Grade 3 or higher": ">=3", "Grade 5": 5}),
        ("grade", {"Any grade": [1, 2, 3, 4, 5], "Grade 3-5": [3, 4, 5], "Death": 5}),
        ("grade", {"Any grade": [1, 2, 3, 4, 5], "Grade 3-4": [3, 4], "Grade 5": 5}),
        ("age", {"Below 65": "<65", "65 or more": ">=65", "75 or more": ">=75"}),
    ],
)
@pytest.mark.parametrize("show", PLACES)
def test_classes_that_are_broad_on_purpose_need_no_note(
    show: Callable[[str, Any], Any], name: str, levels: Any
) -> None:
    assert not_shown(show(name, levels)) == []


COUNTED = "Any dose: 3 subjects with a missing value of arm are counted."


@pytest.mark.parametrize(
    ("levels", "want"),
    [
        (["Placebo", "5 mg", {"Any dose": "!=Placebo"}], [COUNTED]),
        (["Placebo", "5 mg", None, {"Any dose": "!=Placebo"}], [COUNTED]),
        ({**ANY, "Not known": None}, [COUNTED]),
        # The user names the missing value in the class, or leaves it out.
        (["Placebo", "5 mg", {"Any dose": ["5 mg", "160 mg", None]}], []),
        (["Placebo", "5 mg", None, {"Any dose": ["!=Placebo", "not missing"]}], []),
    ],
)  # fmt: skip
def test_a_class_says_that_it_counts_missing_values(levels: Any, want: Any) -> None:
    """Ids 0, 11 and 30 have no treatment: 9 on placebo, 11 on 5 mg, 17 on 160 mg."""
    data = DOSES.copy()
    data.loc[[0, 11, 30], "arm"] = None
    page = only_page(ts.table(data, id="id", levels={"arm": levels}).add_count("arm"))
    assert [note for note in page.notes if note.endswith("counted.")] == want
    place = [note for note in page.notes if "of their own" in note]
    assert place == [LOST.replace("18 subjects", "17 subjects")]
    any_dose = dict(page.rows)["Any dose"][0]
    assert any_dose == ("28 (70.0)" if "missing" in str(levels) else "31 (77.5)")
