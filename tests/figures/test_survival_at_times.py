"""The percent without the event at given times: the same texts as in the table."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

rng = np.random.default_rng(8)
PEOPLE = pd.DataFrame(
    {
        "days": np.ceil(rng.exponential([260] * 80 + [420] * 80)).clip(max=700),
        "arm": ["Placebo"] * 80 + ["Drug"] * 80,
        "sex": ["Women", "Men"] * 80,
    }
)
PEOPLE["died"] = ((rng.random(160) < 0.8) & (PEOPLE["days"] < 700)).astype(int)
SAID = {
    "time": "days", "event": {"died": 1}, "by": "arm", "time_unit": "days",
    "levels": {"arm": ["Placebo", "Drug"]},
}  # fmt: skip


def draw(data=PEOPLE, **more):
    return ts.plot.survival(data, **{**SAID, **more})


def shown(plot) -> dict[tuple[str, str], str]:
    found = plot._spec.results
    return {
        (g, s): text for (_, g), cells in found.texts.items()
        for s, text in cells.items() if s.startswith("at ")
    }  # fmt: skip


def limits(own, t, method, z):
    """Percent and limits at ``t``, by hand: Kaplan and Meier, Greenwood."""
    curve, total = 1.0, 0.0
    for day in sorted(
        own.loc[(own["died"] == 1) & (own["days"] <= t), "days"].unique()
    ):
        n = (own["days"] >= day).sum()
        d = ((own["days"] == day) & (own["died"] == 1)).sum()
        curve, total = curve * (1 - d / n), total + d / (n * (n - d))
    if method == "plain":
        half = z * curve * np.sqrt(total)
        ends = max(curve - half, 0), min(curve + half, 1)
    elif method == "log":
        half = z * np.sqrt(total)
        ends = curve * np.exp(-half), min(curve * np.exp(half), 1)
    else:
        half = z * np.sqrt(total) / np.log(curve)
        ends = curve ** np.exp(-half), curve ** np.exp(half)
    return [100 * v for v in (curve, *ends)]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
@pytest.mark.parametrize("confidence", [0.95, 0.9])
def test_the_texts_are_those_of_the_table(engine, confidence):
    data = PEOPLE if engine == "pandas" else pl.from_pandas(PEOPLE)
    at = [0, 6, 12, 40]
    times = {"time": "days", "time_unit": "days", "display_unit": "months"}
    table = ts.table(
        data, one_row_per_subject=True, columns="arm", levels=SAID["levels"]
    ).add_survival(**times, event={"died": 1}, times=at,
                   stats=f"event-free ({100 * confidence:g}% ci)")  # fmt: skip
    here = shown(draw(data, display_unit="months", times=at, confidence=confidence))
    cells = dict(table.pages[0].rows)
    for t in at:
        want = [re.sub(r"(?<=\() +| +(?= )", "", c) for c in cells[f"At {t} months"]]
        assert [here[g, f"at {t}"] for g in SAID["levels"]["arm"]] == want, t
    assert here["Placebo", "at 40"] == "NE"  # nobody was followed for so long


@pytest.mark.parametrize("method", ["log-log", "log", "plain"])
@pytest.mark.parametrize(("confidence", "z"), [(0.95, 1.959964), (0.9, 1.644854)])
def test_each_method_gives_the_interval_of_its_formula(method, confidence, z):
    plot = draw(times=[100, 300], method=method, confidence=confidence)
    for arm in ("Placebo", "Drug"):
        rows = plot.results.query("group == @arm").set_index("statistic")["value"]
        for t in (100, 300):
            want = limits(PEOPLE[PEOPLE["arm"] == arm], t, method, z)
            got = [rows[f"at {t}{k}"] for k in ("", " ci low", " ci high")]
            assert got == pytest.approx(want, rel=1e-5)
            assert shown(plot)[arm, f"at {t}"].startswith(f"{want[0]:.1f} (")


def test_the_heading_has_the_unit_of_the_axis_and_the_level():
    plot = draw(times=[1, 12], display_unit="months", confidence=0.9)
    seen = texts(plot._layout_of(), "add_stats")
    assert "At 1 month (90% CI)" in seen and "At 12 months (90% CI)" in seen
    assert "At 180 days (95% CI)" in texts(draw(times=180)._layout_of(), "add_stats")
    assert any("percentage without the event" in n for n in plot.notes)
    assert not any("percentage without" in n for n in plot.add_stats("median").notes)
    assert not faults(plot._layout_of())


def test_zero_if_everybody_had_the_event():
    all_ = pd.DataFrame({"t": [1, 2, 3, 4], "d": [1, 1, 1, 1]})
    said = {"time": "t", "event": {"d": 1}, "times": [3, 4, 5], "time_unit": "days"}
    found = shown(ts.plot.survival(all_, **said))
    assert found["All", "at 4"] == found["All", "at 5"] == "0.0 (NE)"
    turned = shown(ts.plot.survival(all_, **said, curve="events"))
    assert turned["All", "at 5"] == "100.0 (NE)"


def test_one_minus_turns_the_value_and_the_limits():
    # 1 of 16 had the event: 93.75 is 93.8, and 6.25 is 6.3, not 100 - 93.8.
    some = pd.DataFrame({"t": [1.0] + [9.0] * 15, "d": [1] + [0] * 15})
    said = {"time": "t", "event": {"d": 1}, "times": 5, "time_unit": "days"}
    straight = ts.plot.survival(some, **said)
    turned = ts.plot.survival(some, **said, curve="events")
    a, b = (p.results.set_index("statistic")["value"] for p in (straight, turned))
    assert a["at 5"] == 93.75 and b["at 5"] == 6.25
    assert b["at 5 ci low"] == pytest.approx(100 - a["at 5 ci high"])
    assert b["at 5 ci high"] == pytest.approx(100 - a["at 5 ci low"])
    text = shown(turned)["All", "at 5"]
    assert text == f"6.3 ({b['at 5 ci low']:.1f}, {b['at 5 ci high']:.1f})"
    assert any("percentage with the event" in n for n in turned.notes)


def test_the_results_have_them_with_their_method():
    rows = (
        draw(times=[100, 200]).results.query("group == 'Drug'").set_index("statistic")
    )
    own = PEOPLE[PEOPLE["arm"] == "Drug"]
    want = ts.stat.kaplan_meier(own["days"], own["died"]).at([100, 200])
    for t, one in zip((100, 200), want, strict=True):
        assert rows.loc[f"at {t}", "value"] == pytest.approx(100 * one.estimate)
        assert rows.loc[f"at {t} ci low", "value"] == pytest.approx(100 * one.conf_low)
        assert rows.loc[f"at {t}", "method"] == "Kaplan-Meier"
        assert rows.loc[f"at {t} ci high", "method"] == "Kaplan-Meier, log-log"


def test_stats_chooses_among_them():
    plot = draw(times=[100, 200])
    seen = texts(plot.add_stats("at 200", "events")._layout_of(), "add_stats")
    assert seen[:2] == ["At 200 days (95% CI)", "Events / N"]
    assert "At 100 days (95% CI)" not in seen
    own = plot.add_stats({"at 200": "Alive at 200 days, %"})
    assert "Alive at 200 days, %" in texts(own._layout_of())
    with pytest.raises(InputError, match="'at 300' needs a time, times="):
        plot.add_stats("at 300")
    with pytest.raises(InputError, match="'at 12' needs a time, times="):
        draw().add_stats("at 12")


def test_a_decimal_comma_and_a_comparison_go_with_the_times():
    plot = draw(times=[100, 200])
    compared = plot.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    assert shown(compared) == shown(plot)
    assert not faults(compared._layout_of())
    comma = shown(plot)["Drug", "at 200"].replace(", ", "; ").replace(".", ",")
    assert comma in texts(plot.formats(decimal_mark=",")._layout_of())


def test_many_times_are_not_printed_until_somebody_chooses():
    with pytest.warns(SummaryWarning, match=r'too many .* \.add_stats\("at 50"'):
        plot = draw(times="every 50")
    seen = texts(plot._layout_of(), "add_stats")
    assert not any(t.startswith("At ") for t in seen)
    assert "At 50 days (95% CI)" in texts(
        plot.add_stats("at 50")._layout_of(), "add_stats"
    )


def test_panels_and_a_group_that_is_missing_in_one():
    some = PEOPLE[~((PEOPLE["sex"] == "Men") & (PEOPLE["arm"] == "Drug"))]
    plot = draw(some, panels="sex", times=[100, 200])
    keys = {k for k, v in plot._spec.results.texts.items() if "at 100" in v}
    assert keys == {("Men", "Placebo"), ("Women", "Placebo"), ("Women", "Drug")}
    assert not faults(plot._layout_of())


@pytest.mark.parametrize(
    ("at", "says"),
    [(-3, "negative"), ([], "times= is empty"), ("soon", "is not clear"),
     (True, "must be numbers"), ([float("inf")], "must be numbers")],
)  # fmt: skip
def test_a_wrong_time_says_what_to_write(at, says):
    with pytest.raises(InputError, match=says):
        draw(times=at, display_unit="months")
    with pytest.raises(InputError, match=says):
        ts.plot.cumulative_incidence(
            PEOPLE,
            **{**SAID, "levels": None},
            competing={"died": 2},
            times=at,
            display_unit="months",
        )


def test_several_times_in_cumulative_incidence():
    data = PEOPLE.assign(end=np.where(PEOPLE["died"] == 1, 1 + PEOPLE.index % 2, 0))
    said = {**SAID, "event": {"end": 1}, "competing": {"end": 2}}
    plot = ts.plot.cumulative_incidence(data, **said, times=[1, 100, 200])
    seen = texts(plot._layout_of(), "add_stats")
    assert [t for t in seen if t.startswith("Until")] == [
        "Until 1 day (95% CI)", "Until 100 days (95% CI)", "Until 200 days (95% CI)",
    ]  # fmt: skip
    rows = plot.results.query("group == 'Drug'").set_index("statistic")
    own = data[data["arm"] == "Drug"]
    want = ts.stat.cumulative_incidence(own["days"], own["end"], cause=1).at([100, 200])
    for t, one in zip((100, 200), want, strict=True):
        assert rows.loc[f"at {t}", "value"] == pytest.approx(100 * one.estimate)
        assert rows.loc[f"at {t} ci low", "value"] == pytest.approx(100 * one.conf_low)
    assert "Until 200 days (95% CI)" in texts(plot.add_stats("at 200")._layout_of())
    with pytest.raises(InputError, match="needs a time, times="):
        plot.add_stats("at 5")


def test_a_time_without_a_unit_stops_and_asks_for_it():
    for unit in (None, ""):
        with pytest.raises(InputError, match=r'times= needs time_unit=.*"days"'):
            draw(times=12, time_unit=unit)
    said = {**SAID, "levels": None, "competing": {"died": 2}, "time_unit": None}
    with pytest.raises(InputError, match=r"cumulative_incidence.*needs time_unit="):
        ts.plot.cumulative_incidence(PEOPLE, **said, times=12)
    study = ts.subject_data(PEOPLE.assign(id=range(160)), id="id", by="arm")
    with pytest.raises(InputError, match="needs time_unit="):
        study.plot.survival(time="days", event={"died": 1}, times=12)
    own = {**SAID, "time_unit": "cycles"}
    assert "At 12 cycles (95% CI)" in texts(draw(**own, times=12)._layout_of())


@pytest.mark.parametrize("unit", ["Days", "day", " DAY "])
def test_a_unit_is_read_as_in_the_tables(unit):
    want = draw(times=1, time_unit="days", display_unit="months")
    for show in ("months", "Month"):
        plot = draw(times=1, time_unit=unit, display_unit=show)
        assert plot._repr_png_() == want._repr_png_()
    assert "Time (Cycles)" in texts(draw(time_unit="Cycles")._layout_of())


@pytest.mark.parametrize("word", ["at", "timepoints", "landmark"])
def test_the_word_of_another_tool_is_an_error(word):
    with pytest.raises(InputError, match="Write times="):
        draw(**{word: [100]})
