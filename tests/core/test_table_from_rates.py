"""Rates, recounted with pandas and scipy for many small trials and a real one.

The rules, by hand: a subject counts until the first event of the row, all events count
for the whole time. The limits are the exact Poisson ones of the chi-square
distribution, as in ``poisson.test`` of R.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from pilot import pilot
from scipy import stats
from table_data import only_page, row

import tabsummary as ts

YEAR = 365.25


def exact(n: int, years: float) -> tuple[float, float, float]:
    low = stats.chi2.ppf(0.025, 2 * n) / 2 if n else 0.0
    high = stats.chi2.ppf(0.975, 2 * n + 2) / 2
    return 100 * n / years, 100 * low / years, 100 * high / years


def recount(people: pd.DataFrame, events: pd.DataFrame, arm: str, term: str) -> Any:
    """Subjects with the event and their time, all events and the whole time."""
    own = people[people["arm"] == arm].set_index("id")["days"]
    rows = events[(events["term"] == term) & events["id"].isin(own.index)]
    first = rows.groupby("id")["day"].min()
    seen = pd.concat([own, first.reindex(own.index)], axis=1).min(axis=1)
    return (len(first), seen.sum() / YEAR), (len(rows), own.sum() / YEAR)


def check(people: pd.DataFrame, events: pd.DataFrame) -> int:
    data = ts.subject_data(people, id="id", by="arm")
    done = 0
    for count in ("subjects", "events"):
        said: dict[str, Any] = {"until": "day"} if count == "subjects" else {}
        table = data.table(events).add_rate(
            "term", count=count, time="days", time_unit="days", **said
        )
        found = table.numbers
        for arm in people["arm"].unique():
            for term in events["term"].unique():
                want = recount(people, events, arm, term)[count == "events"]
                mine = found[(found["group"] == arm) & (found["level"] == term)]
                ours = mine["value"].tolist()  # the rate and its two limits
                assert ours == pytest.approx(exact(*want), rel=1e-9), (arm, term)
                done += 1
    return done


@pytest.mark.parametrize("seed", range(8))
def test_rates_of_random_trials(seed: int) -> None:
    r = np.random.default_rng(seed)
    n = 24
    people = pd.DataFrame(
        {"id": range(n), "arm": ["A", "B"] * 12, "days": r.integers(20, 400, n)}
    )
    events = pd.DataFrame(
        {"id": r.integers(0, n, 30), "term": r.choice(["Rash", "Ache", "Cough"], 30)}
    )
    limit = people["days"].to_numpy()[events["id"]]
    events["day"] = np.ceil(limit * r.uniform(0.01, 1, 30))
    assert check(people, events) == 12


def test_every_rate_of_the_pilot_study() -> None:
    people = pilot("adsl")
    people = people[people["SAFFL"] == "Y"]
    people = people.rename(
        columns={"USUBJID": "id", "TRT01A": "arm", "TRTDUR": "days"}
    )[["id", "arm", "days"]]
    events = pilot("adae")
    events = events[events["TRTEMFL"] == "Y"]
    events = events.rename(
        columns={"USUBJID": "id", "AEBODSYS": "term", "ASTDY": "day"}
    )[["id", "term", "day"]]
    assert check(people, events) > 100


# ---- a crossover: the time of each period

PERIODS = pd.DataFrame({
    "id": [1, 1, 2, 2, 3, 3], "arm": list("ABABAB"), "period": [1, 2, 2, 1, 1, 2],
    "days": [11, 20, 30, 41, 50, 63],
})  # fmt: skip
RECORDS = pd.DataFrame({
    "id": [1, 1, 2, 3], "arm": list("ABBA"), "period": [1, 2, 1, 1],
    "term": list("xxxy"), "day": [3, 4, 5, 60],
})  # fmt: skip


def crossed(where: str | None = None, **words: Any) -> Any:
    people = ts.subject_data(PERIODS, id="id", by="arm", crossover=True)
    table = people.table(RECORDS, row_groups=where)
    said = {"time": "days", "time_unit": "days", "count": "events"} | words
    return table.add_rate("term", stats="{rate:.3f} {years:.4f}", **said)


def test_the_time_of_each_period_belongs_to_its_section() -> None:
    page = only_page(crossed("period"))
    shown = iter(cells for text, cells in page.rows if text.strip() == "x")
    for period in (1, 2):
        cells = next(shown)
        for place, arm in enumerate("AB"):
            own, seen = (
                d[(d["arm"] == arm) & (d["period"] == period)]
                for d in (PERIODS, RECORDS)
            )
            years, n = own["days"].sum() / YEAR, (seen["term"] == "x").sum()
            assert cells[place] == f"{100 * n / years:.3f} {years:.4f}"


def test_the_first_event_ends_the_time_of_its_own_treatment() -> None:
    page = only_page(crossed(count="subjects", until="day"))
    # x in B: subject 1 stops at day 4, subject 2 at day 5, subject 3 has 63 days
    years = (4 + 5 + 63) / YEAR
    assert row(page, "x")[1] == f"{200 / years:.3f} {years:.4f}"
    # y of subject 3 comes at day 60, after the 50 days of the period
    assert any(note.startswith("1 event after the end") for note in page.notes)
