"""``add_rate(rows={...})``: one step, several rows, against rates made in pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts

RNG = np.random.default_rng(5)
SIZE = 70
PEOPLE = pd.DataFrame(
    {
        "id": range(SIZE),
        "arm": RNG.choice(["A", "B"], SIZE),
        "days": RNG.integers(20, 400, SIZE),
    }
)
EVENTS = pd.DataFrame(
    {
        "id": RNG.integers(0, SIZE, 130),
        "serious": RNG.choice(["Y", "N"], 130),
        "grade": RNG.integers(1, 5, 130),
    }
)
EVENTS["day"] = [
    int(RNG.integers(1, last + 1))
    for last in EVENTS.id.map(PEOPLE.set_index("id").days)
]
RULES: dict[str, Any] = {
    "Any event": {},
    "Serious": {"serious": "Y"},
    "Grade 3 or more": {"grade": ">=3"},
    "Serious, grade 4": {"serious": "Y", "grade": 4},
}
ROWS = {
    "Any event": EVENTS,
    "Serious": EVENTS[EVENTS.serious == "Y"],
    "Grade 3 or more": EVENTS[EVENTS.grade >= 3],
    "Serious, grade 4": EVENTS[(EVENTS.serious == "Y") & (EVENTS.grade == 4)],
}


def by_hand(events: pd.DataFrame, count: str, until: str | None) -> list[str]:
    """Events or subjects per 100 years. The time of a subject ends at the first."""
    out = []
    for _, own in PEOPLE.groupby("arm"):
        here = events[events.id.isin(own.id)]
        time = own.set_index("id").days.astype(float)
        if until:
            time.update(here.groupby("id").day.min().astype(float))
        number = len(here) if count == "events" else here.id.nunique()
        out.append(f"{number} / {100 * number / (time.sum() / 365.25):.2f}")
    return out


@pytest.mark.parametrize(
    ("count", "until"), [("subjects", "day"), ("subjects", None), ("events", None)]
)
def test_each_row_has_its_own_events_and_its_own_time(
    count: str, until: str | None
) -> None:
    number = "events" if count == "events" else "n"
    table = ts.subject_data(PEOPLE, id="id", by="arm").table(EVENTS)
    words: dict[str, Any] = {
        "count": count, "time": "days", "time_unit": "days", "until": until,
        "per": "100 years", "stats": f"{{{number}}} / {{rate:.2f}}",
    }  # fmt: skip
    made = dict(only_page(table.add_rate(rows=RULES, **words)).rows)
    assert made == {text: by_hand(own, count, until) for text, own in ROWS.items()}
    steps = table
    for text, where in RULES.items():
        steps = steps.add_rate(rows=text, where=where, **words)
    assert dict(only_page(steps).rows) == made
