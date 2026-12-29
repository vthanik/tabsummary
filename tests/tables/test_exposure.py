"""The time behind a rate: without the first event, and in several rows."""

from __future__ import annotations

from math import exp, sqrt
from typing import Any

import pandas as pd
import pytest
from scipy.stats import chi2, norm

import tabular_summary as ts

PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4], "arm": list("AABB"),
                       "days": [100, 200, 300, 410]})  # fmt: skip
EVENTS = pd.DataFrame({"id": [1, 1, 3, 4], "term": list("xxxy"),
                       "day": [10, 50, 30, 500]})  # fmt: skip
PARTS = pd.DataFrame({
    "id": [1, 1, 2, 2, 3, 3], "arm": list("ABABAB"), "period": [1, 2, 2, 1, 1, 2],
    "days": [11, 20, 30, 41, 50, 63],
})  # fmt: skip
IN_PARTS = pd.DataFrame({
    "id": [1, 1, 2, 3], "arm": list("ABBA"), "period": [1, 2, 1, 1],
    "term": list("xxxy"), "day": [3, 4, 5, 60],
})  # fmt: skip


def rates(events: Any = EVENTS, people: Any = PEOPLE, **options: Any) -> ts.Result:
    usual = {"id": "id", "by": "arm", "time_at_risk": "days", "time_unit": "days"}
    return ts.counts(events, "term", out_of=people, **(usual | options))


def test_subjects_per_total_time_without_a_stop_at_the_first_event() -> None:
    table = rates().stats("{n} {years:.3f} {rate:.3f}")
    for arm in "AB":
        years = PEOPLE.loc[PEOPLE["arm"] == arm, "days"].sum() / 365.25
        who = PEOPLE.loc[PEOPLE["arm"] == arm, "id"]
        n = EVENTS[EVENTS["id"].isin(who) & (EVENTS["term"] == "x")]["id"].nunique()
        assert table.cell("x", arm) == f"{n} {years:.3f} {100 * n / years:.3f}"
    assert (
        "Rate = subjects with the event per 100 subject-years at risk. The full time "
        "at risk counts, also after the event."
    ) in table.notes
    assert "Years = total time at risk of all subjects." in table.notes
    assert "first event" not in " ".join(table.notes)


def test_no_word_about_the_first_event_if_no_event_has_a_day() -> None:
    known = rates(until="day").stats("{rate:.2f}")
    assert "Time at risk ends at the first event." in " ".join(known.notes)
    none = rates(EVENTS.assign(day=None), until="day").stats("{rate:.2f}")
    assert "first event" not in " ".join(none.notes)
    assert "missing" not in " ".join(none.notes)
    assert none.cell("x", "A") == rates().stats("{rate:.2f}").cell("x", "A")


def test_the_time_of_each_period_belongs_to_its_group() -> None:
    table = rates(IN_PARTS, PARTS, total="All").stats("{event rate:.2f} {years:.4f}")
    for arm in ["A", "B", "All"]:
        own = PARTS if arm == "All" else PARTS[PARTS["arm"] == arm]
        events = IN_PARTS if arm == "All" else IN_PARTS[IN_PARTS["arm"] == arm]
        years, n = own["days"].sum() / 365.25, (events["term"] == "x").sum()
        assert table.cell("x", arm) == f"{100 * n / years:.2f} {years:.4f}"
    said = "Time at risk: the rows of a subject in the same group are added up."
    assert said in table.notes
    assert said not in rates(IN_PARTS, PARTS).stats("{event rate:.2f}").notes


def test_the_time_of_each_interval_belongs_to_its_block() -> None:
    table = rates(IN_PARTS, PARTS, within="period").stats(
        "{event rate:.3f} {years:.4f} {at risk}"
    )
    for period in (1, 2):
        for arm in "AB":
            own = PARTS[(PARTS["arm"] == arm) & (PARTS["period"] == period)]
            events = IN_PARTS[(IN_PARTS["arm"] == arm) & (IN_PARTS["period"] == period)]
            years, n = own["days"].sum() / 365.25, (events["term"] == "x").sum()
            expected = f"{100 * n / years:.3f} {years:.4f} {len(own)}"
            assert table.cell(f"{period} > x", arm) == expected


def test_the_first_event_ends_the_time_of_its_own_group() -> None:
    table = rates(IN_PARTS, PARTS, until="day").stats("{rate:.2f} {years:.4f}")
    # x in B: subject 1 stops at day 4, subject 2 at day 5, subject 3 has 63 days
    years = (4 + 5 + 63) / 365.25
    assert table.cell("x", "B") == f"{200 / years:.2f} {years:.4f}"
    # y of subject 3 comes at day 60, after the 50 days of the period
    late = "1 event after the end of the time at risk: included, with the full time"
    assert f"{late} at risk." in table.notes


def test_one_time_that_is_repeated_is_not_added_up() -> None:
    same = PARTS.assign(arm="A", days=PARTS.groupby("id")["days"].transform("sum"))
    with pytest.raises(ts.InputError, match="days is the same in all of them"):
        rates(IN_PARTS.assign(arm="A"), same).stats("event rate")


@pytest.mark.parametrize("method", ["exact", "byar", "normal", "log"])
def test_the_interval_of_a_rate(method: str) -> None:
    table = rates().stats("{event rate:.2f} ({ci:.2f})", rate_ci=method)
    years = PEOPLE.loc[PEOPLE["arm"] == "A", "days"].sum() / 365.25
    z, n = norm.ppf(0.975), 2
    limits = {
        "exact": (chi2.ppf(0.025, 2 * n) / 2, chi2.ppf(0.975, 2 * n + 2) / 2),
        "byar": (n * (1 - 1 / (9 * n) - z / (3 * sqrt(n))) ** 3,
                 (n + 1) * (1 - 1 / (9 * n + 9) + z / (3 * sqrt(n + 1))) ** 3),
        "normal": (max(n - z * sqrt(n), 0), n + z * sqrt(n)),
        "log": (n * exp(-z / sqrt(n)), n * exp(z / sqrt(n))),
    }  # fmt: skip
    low, high = (100 * x / years for x in limits[method])
    assert table.cell("x", "A") == f"{200 / years:.2f} ({low:.2f}, {high:.2f})"
    name = {"exact": "exact Poisson", "byar": "Byar", "normal": "normal approximation",
            "log": "normal approximation on the log scale"}[method]  # fmt: skip
    assert f"95% CI for rates: {name}." in table.notes


def test_an_interval_of_a_rate_that_does_not_exist() -> None:
    with pytest.raises(ts.InputError, match="rate_ci= must be one of 'exact'"):
        rates().stats("rate", rate_ci="poisson")
