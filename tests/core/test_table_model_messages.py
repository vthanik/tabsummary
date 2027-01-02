"""What a model says about its classes, and columns that only the subjects have."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from table_data import EVENTS, SUBJECTS, only_page, row

import tabsummary as ts
from tabsummary import InputError

PEOPLE = SUBJECTS[SUBJECTS.safe == "Y"].assign(
    grade=[*"ABCABCABC"],
    died=[1, 0, 1, 0, 1, 1, 0, 0, 1],
    old=[True, False, False, True, True, False, True, True, False],
)
CLASSES: dict[str, Any] = {"predictors": ["arm", "sex"], "classes": ["arm", "sex"]}


def said_by(make: Any) -> str:
    with pytest.raises(InputError) as found:
        _ = make().pages
    return str(found.value)


@pytest.mark.parametrize(
    ("wanted", "said"),
    [
        ("X", "reference=: sex has no 'X'. It has: 'F', 'M'."),
        ("m", "reference=: sex has no 'm'. Did you mean 'M'?"),
    ],
)
def test_a_reference_that_is_not_there(wanted: str, said: str) -> None:
    made = ts.table(PEOPLE, id="id")
    words = {"reference": {"arm": "Placebo", "sex": wanted}, **CLASSES}
    assert said in said_by(
        lambda: made.add_model("logistic", event={"died": 1}, **words)
    )


def test_a_reference_without_subjects() -> None:
    """The value exists, so a message may not say that the column has no such one."""
    died = {"event": {"died": 1}, "reference": {"arm": "Placebo", "sex": "F"}}
    levels = {"arm": ["Mid", "Placebo", "Drug"]}
    made = ts.table(PEOPLE, id="id", levels=levels)
    words = {**died, "reference": {"arm": "Mid", "sex": "F"}, **CLASSES}
    assert said_by(lambda: made.add_model("logistic", **words)).endswith(
        "reference=: no subject has 'Mid' in arm, so it cannot be the reference. "
        "Write one of these: 'Placebo', 'Drug'."
    )
    gone = PEOPLE[~((PEOPLE["sex"] == "F") & (PEOPLE["arm"] == "Placebo"))]
    made = ts.table(gone, id="id", row_groups="sex").add_model(
        "logistic", event={"died": 1}, predictors="arm", reference={"arm": "Placebo"}
    )
    said = said_by(lambda: made)
    assert "for F: reference=: no subject has 'Placebo' in arm, so" in said
    assert said.endswith("Write one of these: 'Drug'.")
    weighed = PEOPLE.assign(weight=PEOPLE["weight"].where(PEOPLE["arm"] != "Placebo"))
    words = {"predictors": ["arm", "weight"], "reference": {"arm": "Placebo"}}
    made = ts.table(weighed, id="id")
    said = said_by(lambda: made.add_model("logistic", event={"died": 1}, **words))
    assert "'Placebo'} has no complete row: each has an empty cell" in said


def test_a_reference_that_is_empty_for_one_sex_stays_the_reference() -> None:
    """No woman has Placebo: the others are not estimable, and it prints its word."""
    gone = PEOPLE[~((PEOPLE["sex"] == "F") & (PEOPLE["arm"] == "Placebo"))]
    words = {"predictors": "arm*sex", "reference": {"arm": "Placebo", "sex": "F"}}
    table = ts.table(gone, id="id").add_model("linear", value="weight", **words)
    below = row(only_page(table), "Placebo")
    assert below == ["0", "reference", ""]
    assert row(only_page(table), "Drug")[1:] == ["NE", "NE"]


def test_a_value_has_one_class_in_a_model() -> None:
    levels = {"grade": {"A to C": ["A", "B", "C"], "B or C": ["B", "C"]}}
    made = ts.table(PEOPLE, id="id", levels=levels).add_model(
        "logistic",
        event={"died": 1},
        predictors=["grade"],
        classes=["grade"],
        reference={"grade": "A to C"},
    )
    assert "a value of grade belongs to two names." in said_by(lambda: made)


def test_a_class_and_a_number_of_the_subjects_in_a_model_of_records() -> None:
    """The estimates are those of a least squares fit of the joined data."""
    records = EVENTS[EVENTS.id != "S10"].assign(
        score=[3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7]
    )
    records = records.drop_duplicates("id")
    made = ts.subject_data(PEOPLE, id="id", by="arm").table(records)
    page = only_page(
        made.add_model(
            "linear",
            value="score",
            predictors=["sex", "age"],
            classes=["sex"],
            reference={"sex": "F"},
        )
    )
    joined = records.merge(PEOPLE[["id", "sex", "age"]])
    x = np.column_stack([np.ones(8), joined.sex == "M", joined.age]).astype(float)
    _, sex, age = np.linalg.lstsq(x, joined.score.to_numpy(float), rcond=None)[0]
    assert row(page, "F")[:2] == ["5", "reference"]
    assert row(page, "M")[:1] == ["3"]
    assert row(page, "M")[1].startswith(f"{sex:.1f} (")
    assert row(page, "age")[1].startswith(f"{age:.2f} (")


def test_yes_and_no_have_no_as_reference_if_they_do_not_print() -> None:
    """Not old: S02 and S03 are 67.5 years old, S06 and S09 are 72.5."""
    made = ts.table(PEOPLE, id="id").add_model(
        "linear",
        value="age",
        predictors=["arm", "old", "arm*old"],
        classes=["arm", "old"],
        reference={"arm": "Placebo"},
        show=["arm"],
    )
    page = only_page(made)
    assert page.rows[0][0] == "arm, if old is No"
    assert row(page, "Drug")[:2] == ["2", "5.0 (-15.6, 25.6)"]


def test_an_ordinal_value_needs_its_order() -> None:
    made = ts.table(PEOPLE, id="id")
    words = {"predictors": ["arm"], "classes": ["arm"], "reference": {"arm": "Placebo"}}
    said = said_by(lambda: made.add_model("ordinal", value="race", **words))
    assert "say the order of race from low to high, for example levels=" in said


def test_a_model_keeps_no_copy_of_the_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """Of a large study each model kept its matrix until the table was gone."""
    from tabsummary import _add_model

    seen = []
    usual = _add_model.known
    monkeypatch.setattr(
        _add_model, "known", lambda ask: seen.append((usual(ask), ask)) or seen[-1][0]
    )
    words = {"predictors": "arm", "reference": {"arm": "Placebo"}}
    table = ts.table(PEOPLE, id="id").add_model("linear", value="weight", **words)
    assert only_page(table).rows
    (one, asked) = seen[0]
    assert not {"full", "_basis"} & {*vars(one.fit._design)}
    assert not _add_model.read(asked).columns
