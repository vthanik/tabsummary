"""The hazard by interval: recounted by hand, and drawn where the numbers say."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._measure import plain

LUNG = Path(__file__).parents[2] / "docs/examples/data/lung.csv"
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


def draw(data=PEOPLE, **more):
    return ts.plot.hazard(data, **{**SAID, "by": "arm", **more})


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def by_hand(table, start, end):
    """The actuarial hazard and its standard error."""
    here = table[(table["days"] >= start) & (table["days"] < end)]
    events, lost = here["died"].sum(), (1 - here["died"]).sum()
    n = (table["days"] >= start).sum() - lost / 2
    width = end - start
    rate = events / (width * (n - events / 2))
    if not events:
        return rate, np.nan
    return rate, rate * np.sqrt((1 - (rate * width / 2) ** 2) / events)


def test_the_hazard_is_events_per_subject_and_time():
    plot = draw(width=20, time_unit="days").error_bars()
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
        if error > 1e-9:
            assert row.conf_high == pytest.approx(rate + 1.959964 * error)
            low = max(rate - 1.959964 * error, 0)
            assert row.conf_low == pytest.approx(low, abs=1e-9)
        else:
            assert np.isnan(row.conf_high)
    assert rows.groupby("group")["events"].sum().to_dict() == (
        PEOPLE.groupby("arm")["died"].sum().to_dict()
    )


def test_the_picture_shows_the_numbers():
    plot = draw(width=20, time_unit="days").error_bars()
    groups = plot.numbers.groupby("group")
    for line, bars, (name, own) in zip(
        marks(plot, "lines"), marks(plot, "error_bars"), groups, strict=True
    ):
        assert line.group == bars.group == name and line.steps
        assert [*line.x] == [*own["start"], own["end"].iloc[-1]]
        assert [*line.y] == [*own["hazard"], own["hazard"].iloc[-1]]
        known = own.dropna(subset="conf_high")
        assert [*bars.y] == [*known["conf_low"]] and [*bars.y2] == [*known["conf_high"]]
        assert ((bars.x > known["start"]) & (bars.x < known["end"])).all()
    page = plot._layout_of()
    assert "Hazard rate (events per subject-day)" in texts(page)
    said = "Hazard rate = events per subject and unit of time in intervals of 20 days"
    assert any(n.startswith(said) for n in plot.notes)
    assert (
        "Error bars = 95% CI for the hazard rate (normal approximation)." in plot.notes
    )
    assert not any("Kaplan" in n or "median" in n.lower() for n in plot.notes)
    assert faults(page) == []


def test_intervals_are_shown_if_asked_and_the_axis_holds_them():
    first, more = draw(width=60), draw(width=60).error_bars()
    assert marks(first, "error_bars") == []
    assert not any("CI" in n for n in first.notes)
    assert first.numbers["conf_high"].notna().any()
    high = {p: p._layout_of().plots[0].y.scale.high for p in (first, more)}
    top = first.numbers["hazard"].max()
    assert top < high[first] < 1.1 * top
    assert high[more] >= more.numbers["conf_high"].max() > high[first]
    with pytest.raises(InputError, match="has its interval already"):
        draw().error_bars(times=[20])


def test_an_event_at_the_last_edge_has_an_interval():
    table = pd.DataFrame({"id": [1, 2, 3], "days": [4, 10, 20], "died": 1})
    rows = ts.plot.hazard(table, **SAID, width=10).numbers
    assert rows["events"].tolist() == [1, 1, 1]
    assert rows["start"].tolist() == [0, 10, 20]


def test_no_interval_where_everybody_had_the_event():
    """The formula gives an error of 0 there, which would look like certainty."""
    table = pd.DataFrame({"id": [1, 2, 3], "days": [4, 10, 20], "died": 1})
    plot = ts.plot.hazard(table, **SAID, width=10).error_bars()
    last = plot.numbers.iloc[-1]
    assert last["hazard"] == pytest.approx(0.2) and np.isnan(last["conf_high"])
    assert max(marks(plot, "error_bars")[0].x) < 20


def test_another_confidence_unit_and_panels():
    few = draw(by=None, width=20, confidence=0.5)
    row = few.numbers.iloc[0]
    assert row["conf_high"] - row["hazard"] == pytest.approx(
        0.67449 * row["std_error"], rel=1e-4
    )
    assert any("50% CI" in n for n in few.error_bars().notes)
    months = draw(width=1, time_unit="days", display_unit="months", panels="sex")
    assert set(months.numbers["panel"]) == {"F", "M"}
    own = PEOPLE[(PEOPLE["sex"] == "F") & (PEOPLE["arm"] == "A")]
    first = months.numbers.iloc[0]
    rate, _ = by_hand(own, 0, 30.4375)
    assert first["hazard"] == pytest.approx(rate * 30.4375)
    assert "in intervals of 1 month (life table)" in " ".join(months.notes)
    label = "Hazard rate (events per subject-month)"
    assert months._spec.panels[0].y.label == label
    assert faults(months._layout_of()) == []


def test_the_interval_is_chosen_and_the_numbers_at_risk_stand_below():
    plot = draw(time_unit="days")
    assert 4 <= plot.numbers.groupby("group").size().max() <= 14
    found = [plain(t.line) for t in plot._layout_of().texts if t.part == "axis_table"]
    assert "Number at risk" in found
    assert found.count("100") == 2  # both groups at day 0
    none = draw().axis_table(visible=False)
    assert "Number at risk" not in texts(none._layout_of())


def test_the_hazard_on_a_log_axis():
    """An interval without an event has no place there: its line leaves the plot."""
    plot = draw(width=30).y_axis(scale="log")
    rates = plot.numbers["hazard"]
    assert (rates == 0).any()
    page = plot._layout_of()
    scale = page.plots[0].y.scale
    assert scale.log and 0 < scale.low < rates[rates > 0].min() < scale.high
    assert "Outside the range of the axes: a part of the lines." in plot.notes
    assert faults(page) == []


def test_no_name_stands_on_a_line_that_leaves_a_log_axis():
    """Seen in a picture: a name lay on the line that goes down to 0."""
    people = pd.read_csv(LUNG)
    plot = ts.plot.hazard(
        people, time="days", event={"died": 1}, by="sex", time_unit="days",
        display_unit="months", width=6,
    ).y_axis(scale="log").legend("lines")  # fmt: skip
    page = plot._layout_of()
    area = page.plots[0]
    ends = {m.x[np.flatnonzero(m.y == 0)[0]] for m in area.marks if (m.y == 0).any()}
    assert ends == {30}
    x = area.at(np.array([30.0]), np.array([0.1]))[0][0]
    names = [t for t in page.texts if t.part == "legend"]
    assert {plain(t.line) for t in names} == {"Men", "Women"}
    for text in names:
        assert not text.corners[:, 0].min() < x < text.corners[:, 0].max()


@pytest.mark.parametrize("kind", [pd.DataFrame, pl.DataFrame])
def test_the_numbers_come_in_the_library_of_the_data(kind):
    plot = draw(kind(PEOPLE.to_dict("list")))
    assert isinstance(plot.numbers, kind) and isinstance(plot.results, kind)


def test_subjects_of_a_study():
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    plot = study.plot.hazard(time="days", event={"died": 1}, width=20)
    pd.testing.assert_frame_equal(plot.numbers, draw(width=20).numbers)


@pytest.mark.parametrize(
    ("more", "said"),
    [
        ({"time": None}, 'name the variables, time="months"'),
        ({"width": 0}, "write how long an interval is, such as 7"),
        ({"width": True}, "write how long an interval is, such as 7"),
        ({"width": "7"}, "write how long an interval is, such as 7"),
        ({"width": 0.01}, "that makes .* intervals"),
        ({"by": "arms"}, "Did you mean 'arm'"),
        ({"panels": "sexx"}, "panels=: there is no variable 'sexx'"),
    ],
)
def test_errors_say_what_to_write(more, said):
    with pytest.raises(InputError, match=said):
        draw(**more)


@pytest.mark.parametrize("groups", [1, 6, 12])
@pytest.mark.parametrize("width", [3.5, 7])
def test_many_groups_with_long_names(groups, width):
    many = PEOPLE.assign(arm=[f"Group {i % groups} with a long name" for i in range(N)])
    plot = draw(many).error_bars().layout(width=width)
    assert faults(plot._layout_of()) == []


def test_one_subject_nobody_and_no_event():
    one = draw(PEOPLE[PEOPLE["died"] == 1].head(1))
    assert len(one.numbers) >= 1 and faults(one._layout_of()) == []
    with pytest.warns(SummaryWarning, match="holds nothing"):
        nobody = draw(PEOPLE.head(0), levels={"arm": ["A", "B"]})
    assert "No values" in texts(nobody._layout_of())
    with pytest.warns(SummaryWarning, match="never holds"):
        alive = draw(PEOPLE.assign(died=0))
    assert set(alive.numbers["hazard"]) == {0}
    assert faults(alive.error_bars()._layout_of()) == []
