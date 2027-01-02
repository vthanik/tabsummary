"""States over time: each area is recounted from the periods at many moments."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from matplotlib.colors import to_hex

import tabsummary as ts
from tabsummary import InputError

ORDER = ["Dead", "Stopped", "On treatment"]


def _periods() -> pd.DataFrame:
    rng, rows = np.random.default_rng(8), []
    for i in range(80):
        cuts = [0.0, *np.sort(rng.uniform(0, 100, rng.integers(0, 3))), 100.0]
        if i % 4 == 0:
            cuts[-1] = float(rng.uniform(cuts[-2], 100))  # left early
        names = ["On treatment", "Stopped", "Dead"]
        for name, a, b in zip(names, cuts, cuts[1:], strict=False):
            rows.append(
                {"id": i, "arm": "AB"[i % 2], "state": name, "from": a, "to": b}
            )
    return pd.DataFrame(rows)


DATA = _periods()
SAID = {"start": "from", "end": "to", "id": "id"}


def draw(data=DATA, state="state", **more):
    more = {**SAID, "levels": {"state": ORDER}, **more}
    return ts.plot.states(data, state, **more)


def areas(plot, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == "areas"]


# ---- the numbers


def test_areas_are_the_percent_of_those_followed():
    plot = draw(by="arm")
    rows = plot.numbers
    assert [*rows] == ["panel", "time", "state", "n", "at_risk", "percent"]
    for (arm, at), own in rows.groupby(["panel", "time"]):
        now = DATA[(DATA["arm"] == arm) & (DATA["from"] <= at + 1e-8)]
        now = now[now["to"] > at + 1e-8]
        assert set(own["at_risk"]) == {len(now)}
        count = now["state"].value_counts()
        assert dict(zip(own["state"], own["n"], strict=True)) == {
            s: count.get(s, 0) for s in ORDER
        }
        assert own["percent"].sum() == pytest.approx(100)
    # The highest edge of each area is the sum of the states below it.
    page = plot._layout_of()
    assert texts(page, "panel_labels") == ["A (N = 40)", "B (N = 40)"]
    for i, (_, own) in enumerate(rows.groupby("panel")):
        table = own.pivot(index="time", columns="state", values="percent")[ORDER]
        edges = table.cumsum(axis=1)
        assert [m.group for m in areas(plot, i)] == ORDER
        for m in areas(plot, i):
            assert m.steps
            assert m.x[:-1] == pytest.approx(table.index)
            assert m.y2[:-1] == pytest.approx(edges[m.group])
            assert (m.y2 - m.y)[:-1] == pytest.approx(table[m.group])
            assert m.y2[-1] == m.y2[-2]  # as high until the last period ends
    assert faults(page) == []


def test_results_count_subjects_and_periods():
    results = draw(by="arm").results.set_index(["panel", "state", "statistic"])
    for (arm, state), own in DATA.groupby(["arm", "state"]):
        assert results.loc[(arm, state, "subjects"), "value"] == own["id"].nunique()
        assert results.loc[(arm, state, "periods"), "value"] == len(own)
    assert results.loc[("A", "", "subjects"), "value"] == 40


def test_numbers_at_risk_stand_below():
    plot = draw().x_axis(ticks="every 25")
    want = [80]
    for at in (25, 50, 75, 100):
        want.append(int(((DATA["from"] < at) & (DATA["to"] >= at)).sum()))
    page = plot._layout_of()
    assert texts(page, "axis_table") == ["Number at risk", *map(str, want)]
    # The numbers stand under their ticks.
    ticks = {t: v for t, v in zip(want, page.plots[0].x.places, strict=True)}
    assert len(ticks) > 1
    without = plot.axis_table(visible=False)._layout_of()
    assert texts(without, "axis_table") == []


def test_a_gap_is_not_part_of_the_100_percent():
    gap = pd.DataFrame({
        "id": [1, 1, 2, 3], "state": ["On", "Off", "On", "On"],
        "from": [0, 5, 0, 0], "to": [4, 10, 10, 10],
    })  # fmt: skip
    plot = draw(gap, levels=None).x_axis(ticks=[0, 4, 4.5, 5, 10])
    page = plot._layout_of()
    assert texts(page, "axis_table")[1:] == ["3", "3", "2", "2", "3"]
    # Nobody at all is followed from 4 to 5: the areas have a hole.
    plot = draw(gap.iloc[:2], levels=None)
    rows = plot.numbers.set_index(["time", "state"])
    assert (rows.loc[4, "at_risk"] == 0).all() and rows.loc[4, "percent"].isna().all()
    assert rows.loc[(5, "Off"), "percent"] == 100
    assert np.isnan(areas(plot)[0].y2[1]) and faults(plot._layout_of()) == []
    assert plot.show(names=True)._svg


def test_a_state_that_is_not_in_levels_still_counts_in_the_100_percent():
    whole = draw().numbers
    plot = draw(levels={"state": ORDER[:2]})
    pd.testing.assert_frame_equal(
        plot.numbers, whole[whole["state"].isin(ORDER[:2])].reset_index(drop=True)
    )
    assert any(n.startswith("White area = subjects with another") for n in plot.notes)
    assert texts(plot._layout_of(), "legend") == ORDER[:2]


def test_days_and_dates_hold_their_last_day():
    table = pd.DataFrame({"id": [1, 1], "s": ["on", "off"], "a": [1, 8], "b": [7, 10]})
    said = {"start": "a", "end": "b", "id": "id"}
    plot = ts.plot.states(table, "s", **said, time_unit="days")
    assert sorted(set(plot.numbers["time"])) == [0, 7]
    day = pd.Timestamp("2023-12-31")
    dated = table.assign(**{k: day + pd.to_timedelta(table[k], "D") for k in "ab"})
    plot = ts.plot.states(dated, "s", **said)
    assert [str(v)[:10] for v in plot.numbers["time"].unique()] == [
        "2024-01-01", "2024-01-08",
    ]  # fmt: skip
    page = plot._layout_of()
    assert texts(page, "axis_labels") == ["Date", "Subjects (%)"]
    assert faults(page) == []


def test_another_unit():
    table = DATA.assign(**{k: DATA[k] * 7 for k in ("from", "to")})
    weeks = draw(table, time_unit="weeks")
    years = draw(table, time_unit="weeks", display_unit="years")
    assert years.numbers["time"].max() == pytest.approx(
        weeks.numbers["time"].max() * 7 / 365.25
    )
    assert "Time (years)" in texts(years._layout_of(), "axis_labels")


def test_the_same_with_polars_and_from_subject_data():
    want = draw(by="arm").numbers
    some = draw(pl.from_pandas(DATA), by="arm").numbers
    assert isinstance(some, pl.DataFrame)
    assert some["percent"].to_list() == want["percent"].tolist()
    people = ts.subject_data(DATA.drop_duplicates("id")[["id", "arm"]], id="id",
                             by="arm")  # fmt: skip
    other = people.plot.states(
        DATA, "state", start="from", end="to", levels={"state": ORDER}
    )
    pd.testing.assert_frame_equal(other.numbers, want)


# ---- what is there


def test_periods_without_an_end_and_subjects_without_a_row_are_told():
    table = DATA.copy()
    table.loc[3, "to"] = np.nan
    people = pd.DataFrame({"id": range(83)})
    notes = " ".join(draw(table, subject_data=people).notes)
    assert "Not shown: 1 period with missing start or end." in notes
    assert "4 of 83 subjects are not shown: 4 with no period." in notes


def test_a_method_changes_a_state(tmp_path):
    plot = draw().group("Dead", color="black").areas(group="Stopped", hatch="/")
    looks = plot._looks()
    found = {m.group: looks.look("areas", m.group, own=m.own) for m in areas(plot)}
    assert to_hex(found["Dead"]["color"]) == "#000000"
    assert found["Stopped"]["hatch"] == "/" and not found["Dead"]["hatch"]
    plot.save(path := tmp_path / "a.svg")
    assert "<pattern" in path.read_text()
    hidden = draw().group("Dead", visible=False)._layout_of()
    assert "Dead" not in texts(hidden, "legend")


@pytest.mark.parametrize(
    ("table", "more", "said"),
    [
        (DATA, {"end": None}, "name three variables"),
        (DATA, {"id": None}, "name the variable with the subject"),
        (DATA.assign(**{"from": 0.0}), {}, "is in two states at 0"),
        (DATA, {"start": "to", "end": "from"}, "a period of subject .* ends before"),
        (DATA, {"display_unit": "months"}, "needs time_unit="),
        (DATA, {"start": "form"}, "Did you mean 'from'"),
    ],
)
def test_errors_say_what_to_write(table, more, said):
    with pytest.raises(InputError, match=said):
        draw(table, **more)


def test_only_the_number_at_risk_is_known_below():
    page = draw().axis_table({"at risk": "Followed"})._layout_of()
    assert texts(page, "axis_table")[0] == "Followed"
    with pytest.raises(InputError, match="at risk"):
        draw().axis_table("events")._layout_of()


# ---- other data


@pytest.mark.parametrize("rows", [0, 1])
def test_nearly_no_data(rows):
    page = draw(DATA.iloc[:rows], levels=None)._layout_of()
    assert faults(page) == []
    assert ("No values" in texts(page)) == (rows == 0)


@pytest.mark.parametrize("letters", [5, 12])
@pytest.mark.parametrize("width", ["89mm", "18cm"])
def test_many_panels_and_long_names(width, letters):
    table = DATA.assign(
        arm=[f"Dose {i % 12} of the new drug, once a day" for i in DATA["id"]],
        state="A long name for " + DATA["state"],
    )
    plot = draw(table, by="arm", levels=None).layout(width=width)
    page = plot.font(fontsize=letters)._layout_of()
    assert len(page.plots) == 12
    assert faults(page) == []
