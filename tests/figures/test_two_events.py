"""``event={"death": 1, "stroke": 1}`` in a figure: the same note as in a table."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts

pytestmark = pytest.mark.filterwarnings("ignore:roc.*the area")
"""The score of these data is chance."""
R = np.random.default_rng(7)
DATA = pd.DataFrame(
    {
        "id": range(200),
        "days": R.integers(1, 400, 200),
        "dose": R.choice([0, 5, 10, 20], 200),
        "sex": R.choice(["F", "M"], 200),
        "death": R.integers(0, 2, 200),
        "stroke": R.integers(0, 2, 200),
    }
)
DATA["other"] = np.where(DATA["death"] == 1, 0, R.integers(0, 2, 200))
BOTH = {"death": 1, "stroke": 1}
SAID = "An event needs death = 1 and stroke = 1."
TIMES: dict[str, Any] = {"id": "id", "time": "days", "time_unit": "days"}


def survival(event: Any, **words: Any) -> Any:
    return ts.plot.survival(DATA, event=event, **TIMES, **words)


def hazard(event: Any, **words: Any) -> Any:
    return ts.plot.hazard(DATA, event=event, **TIMES, **words)


def competing(event: Any, **words: Any) -> Any:
    return ts.plot.cumulative_incidence(
        DATA, event=event, competing={"other": 1}, **TIMES, **words
    )


def roc(event: Any, **words: Any) -> Any:
    return ts.plot.roc(DATA, "days", id="id", event=event, **words)


def dose(event: Any, **words: Any) -> Any:
    return ts.plot.dose_response(DATA, x="dose", id="id", event=event, **words)


FIGURES = [survival, hazard, competing, roc, dose]


def notes(plot: Any) -> str:
    return " ".join(plot._spec.notes)


@pytest.mark.parametrize("figure", FIGURES)
def test_a_note_says_that_an_event_needs_both(figure: Any) -> None:
    assert SAID in notes(figure(BOTH))


@pytest.mark.parametrize("figure", FIGURES)
def test_one_variable_needs_no_note(figure: Any) -> None:
    assert "An event needs" not in notes(figure({"death": 1}))


@pytest.mark.parametrize("figure", FIGURES)
def test_the_note_has_the_labels_and_stands_once_for_all_panels(figure: Any) -> None:
    text = notes(figure(BOTH, labels={"death": "Died"}, panels="sex"))
    assert text.count("An event needs Died = 1 and stroke = 1.") == 1


def test_a_competing_event_of_two_variables_has_its_name() -> None:
    def of(other: Any) -> str:
        return notes(
            ts.plot.cumulative_incidence(
                DATA, event={"Relapse": {"death": 0}}, competing=other, **TIMES
            )
        )

    assert f"Death: an event needs {SAID[15:]}" in of({"Death": BOTH})
