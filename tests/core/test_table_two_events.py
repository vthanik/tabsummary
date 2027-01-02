"""``event={"death": 1, "stroke": 1}``: both must be true, and a note says so."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts

R = np.random.default_rng(7)
DATA = pd.DataFrame(
    {
        "id": range(200),
        "days": R.integers(1, 400, 200),
        "age": R.integers(40, 80, 200),
        "sex": R.choice(["F", "M"], 200),
        "death": R.integers(0, 2, 200),
        "stroke": R.integers(0, 2, 200),
        "grade": R.integers(1, 6, 200),
    }
)
BOTH = {"death": 1, "stroke": 1}
SAID = "An event needs death = 1 and stroke = 1."


def survival(event: Any, **words: Any) -> Any:
    return ts.table(DATA, id="id", **words).add_survival(
        time="days", time_unit="days", event=event, stats=["events (%)", "median"]
    )


def logistic(event: Any, **words: Any) -> Any:
    table = ts.table(DATA, id="id", **words)
    return table.add_model("logistic", event=event, predictors=["age"])


def cox(event: Any, **words: Any) -> Any:
    table = ts.table(DATA, id="id", **words)
    return table.add_model("cox", time="days", event=event, predictors=["age"])


STEPS = [survival, logistic, cox]


@pytest.mark.parametrize("step", STEPS)
def test_a_note_says_that_an_event_needs_both(step: Any) -> None:
    assert SAID in only_page(step(BOTH)).notes


@pytest.mark.parametrize("step", STEPS)
def test_one_variable_needs_no_note(step: Any) -> None:
    for event in ({"death": 1}, {"grade": [4, 5]}):
        assert "An event needs" not in " ".join(only_page(step(event)).notes)


def test_the_number_is_that_of_the_subjects_with_both() -> None:
    count = int(((DATA["death"] == 1) & (DATA["stroke"] == 1)).sum())
    assert only_page(survival(BOTH)).rows[0][1][0].startswith(f"{count} (")


@pytest.mark.parametrize("step", STEPS)
def test_the_note_has_the_labels_and_every_condition(step: Any) -> None:
    event = {"death": 1, "stroke": 1, "grade": ">=3"}
    notes = only_page(step(event, labels={"death": "Died"})).notes
    assert "An event needs Died = 1, stroke = 1 and grade of 3 or more." in notes


@pytest.mark.parametrize("step", STEPS)
def test_sections_have_the_note_once(step: Any) -> None:
    text = " ".join(only_page(step(BOTH, row_groups="sex")).notes)
    assert text.count("needs death = 1 and stroke = 1") == 1


@pytest.mark.parametrize(
    ("first", "name"), [("other", "Days"), ("days", "Days (2 of 2)")]
)
def test_two_steps_say_which_of_them_it_is(first: str, name: str) -> None:
    """If both blocks have the same line above, the note counts them."""
    data = DATA.assign(other=DATA["days"])
    table = ts.table(data, id="id", labels={"other": "Other"})
    words: dict[str, Any] = {"time_unit": "days", "stats": "events (%)"}
    made = table.add_survival(time=first, event={"death": 1}, **words)
    made = made.add_survival(time="days", event=BOTH, **words)
    notes = [note for note in only_page(made).notes if "event needs" in note]
    assert notes == [f"{name}: an event needs death = 1 and stroke = 1."]


def test_two_models_say_which_of_them_it_is() -> None:
    """Both have a row "age", so the note says that it is about a model."""
    words: dict[str, Any] = {"predictors": ["age"]}
    said = []
    for labels in (({}, {}), ({"label": "Death"}, {"label": "Stroke"})):
        table = ts.table(DATA, id="id")
        for event, label in zip((BOTH, {"stroke": 1}), labels, strict=True):
            table = table.add_model("logistic", event=event, **words, **label)
        said += [note for note in only_page(table).notes if "event needs" in note]
    assert said == [
        "Model (age, 1 of 2): an event needs death = 1 and stroke = 1.",
        "Model (Death): an event needs death = 1 and stroke = 1.",
    ]


def test_models_beside_each_other_are_one_step_in_the_note() -> None:
    words: dict[str, Any] = {"predictors": ["age", "days"], "classes": []}
    words["estimates"] = ["crude", "adjusted"]
    table = ts.table(DATA.assign(days=DATA["days"] % 7), id="id")
    table = table.add_model("logistic", event=BOTH, **words)
    table = table.add_model("logistic", event={"stroke": 1}, **words)
    notes = [note for note in only_page(table).notes if "event needs" in note]
    assert notes == [
        "Model (age, days, 1 of 2): an event needs death = 1 and stroke = 1."
    ]
