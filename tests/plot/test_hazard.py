"""The hazard by interval: recounted by hand, and drawn where the table says."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

RNG = np.random.default_rng(5)
N = 200
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": ["A", "B"] * (N // 2),
        "sex": ["F"] * (N // 2) + ["M"] * (N // 2),
        "days": RNG.exponential([60, 110] * (N // 2)).round() + 1,
        "died": RNG.integers(0, 2, N),
    }
)
SAID = {"time": "days", "event": {"died": 1}, "id": "id"}


def by_hand(table: pd.DataFrame, start: float, end: float) -> tuple[float, float]:
    """The actuarial hazard and its standard error."""
    here = table[(table["days"] >= start) & (table["days"] < end)]
    events, lost = here["died"].sum(), (1 - here["died"]).sum()
    n = (table["days"] >= start).sum() - lost / 2
    width = end - start
    rate = events / (width * (n - events / 2))
    if not events:
        return rate, np.nan
    return rate, rate * np.sqrt((1 - (rate * width / 2) ** 2) / events)


def test_the_hazard_is_events_per_subject_and_time() -> None:
    plot = ts.plot.hazard(
        PEOPLE, **SAID, by="arm", width=20, stats="hazard (ci)", time_unit="days"
    )
    rows = plot.numbers
    assert len(rows) > 15
    for row in rows.itertuples():
        own = PEOPLE[PEOPLE["arm"] == row.group]
        rate, error = by_hand(own, row.start, row.end)
        inside = own["days"].between(row.start, row.end, inclusive="left")
        assert row.hazard == pytest.approx(rate)
        assert row.at_risk == (own["days"] >= row.start).sum()
        assert row.events == own[inside]["died"].sum()
        assert row.censored == (1 - own[inside]["died"]).sum()
        if row.events:
            assert row.std_error == pytest.approx(error)
            assert row.high == pytest.approx(rate + 1.959964 * error)
            assert row.low == pytest.approx(max(rate - 1.959964 * error, 0), abs=1e-9)
        else:
            assert np.isnan(row.high)
    assert rows.groupby("group")["events"].sum().to_dict() == (
        PEOPLE.groupby("arm")["died"].sum().to_dict()
    )
    # What is drawn is what the table says.
    ax = plot.pages[0].axes[0]
    steps = [v for v in ax.lines if v.get_drawstyle() == "steps-post"]
    for line, (_, own) in zip(steps, rows.groupby("group"), strict=True):
        x, y = line.get_data()
        assert list(x) == [*own["start"], own["end"].iloc[-1]]
        assert list(y) == [*own["hazard"], own["hazard"].iloc[-1]]
    assert ax.get_ylabel() == "Hazard (events per subject-day)"
    said = "Hazard = events per subject and unit of time in intervals of 20 days"
    assert any(n.startswith(said) for n in plot.notes)
    assert any("95% CI for the hazard" in n for n in plot.notes)
    assert not any("Kaplan" in n or "median" in n.lower() for n in plot.notes)
    check_readable(plot)


def test_an_event_at_the_last_edge_has_an_interval() -> None:
    table = pd.DataFrame({"id": [1, 2, 3], "days": [4, 10, 20], "died": 1})
    rows = ts.plot.hazard(table, **SAID, width=10).numbers
    assert rows["events"].tolist() == [1, 1, 1]
    assert rows["start"].tolist() == [0, 10, 20]


def test_se_other_confidence_unit_and_panels() -> None:
    one = ts.plot.hazard(PEOPLE, **SAID, width=20, stats="hazard (se)").numbers
    use = one[one["events"] > 0]
    assert (use["high"] - use["hazard"]).tolist() == pytest.approx(
        use["std_error"].tolist()
    )
    few = ts.plot.hazard(
        PEOPLE, **SAID, width=20, stats="hazard (ci)", confidence=0.5
    ).numbers
    assert (few["high"][0] - few["hazard"][0]) == pytest.approx(
        0.67449 * few["std_error"][0], rel=1e-4
    )
    months = ts.plot.hazard(
        PEOPLE, **SAID, width=1, time_unit="days", show_in="months", by="arm",
        panels="sex",
    )  # fmt: skip
    assert set(months.numbers["panel"]) == {"F", "M"}
    own = PEOPLE[(PEOPLE["sex"] == "F") & (PEOPLE["arm"] == "A")]
    first = months.numbers.iloc[0]
    rate, _ = by_hand(own, 0, 30.4375)
    assert first["hazard"] == pytest.approx(rate * 30.4375)
    assert "in intervals of 1 month (life table)" in " ".join(months.notes)
    check_readable(months)


def test_the_interval_is_chosen_and_the_numbers_at_risk_stand_below() -> None:
    plot = ts.plot.hazard(PEOPLE, **SAID, by="arm", time_unit="days")
    many = plot.numbers.groupby("group").size()
    assert 4 <= many.max() <= 14
    assert "Number at risk" in words(plot.pages[0])
    none = ts.plot.hazard(PEOPLE, **SAID, by="arm", numbers_below=False)
    assert "Number at risk" not in words(none.pages[0])


@pytest.mark.parametrize(
    ("more", "said"),
    [
        ({"time": None}, 'name the columns, time="months"'),
        ({"width": 0}, "write how long an interval is, such as 7"),
        ({"width": True}, "write how long an interval is, such as 7"),
        ({"width": 0.01}, "that makes .* intervals"),
        ({"stats": "rate"}, "stats"),
        ({"y_axis": "log", "width": 5}, "a hazard of 0"),
    ],
)
def test_errors_say_what_to_write(more: dict[str, object], said: str) -> None:
    with pytest.raises(InputError, match=said):
        ts.plot.hazard(PEOPLE, **{**SAID, **more})


def test_one_subject() -> None:
    one = ts.plot.hazard(PEOPLE.head(1), **SAID)
    assert len(one.numbers) >= 1
    check_readable(one)
