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


def in_table(table, label: str) -> dict[str, str]:
    """Cells of the table without the spaces that line them up."""
    return {
        g: re.sub(r"(?<=\() +| +(?= )", "", table.cell(label, g))
        for g in SAID["levels"]["arm"]
    }


@pytest.mark.parametrize("engine", ["pandas", "polars"])
@pytest.mark.parametrize("method", ["log-log", "log", "plain"])
@pytest.mark.parametrize("confidence", [0.95, 0.9])
def test_the_texts_are_those_of_the_table(engine, method, confidence):
    data = PEOPLE if engine == "pandas" else pl.from_pandas(PEOPLE)
    more = {
        "show_in": "months", "at": [0, 6, 12, 40], "method": method,
        "confidence": confidence,
    }  # fmt: skip
    table = ts.survival(data, **SAID, **more)
    here = shown(draw(data, **more))
    for t in more["at"]:
        cells = in_table(table, f"At {t} months")
        assert {g: here[g, f"at {t}"] for g in cells} == cells, t
    assert here["Placebo", "at 40"] == "NE"  # nobody was followed for so long
    assert shown(table.plot()) == here


def test_the_heading_has_the_unit_of_the_axis_and_the_level():
    plot = draw(at=[1, 12], show_in="months", confidence=0.9)
    seen = texts(plot._layout_of(), "stats")
    assert "At 1 month (90% CI)" in seen and "At 12 months (90% CI)" in seen
    assert "At 180 days (95% CI)" in texts(draw(at=180)._layout_of(), "stats")
    assert "At 180 (95% CI)" in texts(draw(at=180, time_unit=None)._layout_of())
    assert any("percentage without the event" in n for n in plot.notes)
    assert not any("percentage without" in n for n in plot.stats("median").notes)
    assert not faults(plot._layout_of())


def test_zero_if_everybody_had_the_event():
    all_ = pd.DataFrame({"t": [1, 2, 3, 4], "d": [1, 1, 1, 1]})
    said = {"time": "t", "event": {"d": 1}, "at": [3, 4, 5]}
    found = shown(ts.plot.survival(all_, **said))
    assert found["All", "at 4"] == found["All", "at 5"] == "0.0 (NE)"
    turned = shown(ts.plot.survival(all_, **said, one_minus=True))
    assert turned["All", "at 5"] == "100.0 (NE)"


def test_one_minus_turns_the_value_and_the_limits():
    # 1 of 16 had the event: 93.75 is 93.8, and 6.25 is 6.3, not 100 - 93.8.
    some = pd.DataFrame({"t": [1.0] + [9.0] * 15, "d": [1] + [0] * 15})
    said = {"time": "t", "event": {"d": 1}, "at": 5}
    straight = ts.plot.survival(some, **said)
    turned = ts.plot.survival(some, **said, one_minus=True)
    a, b = (p.results.set_index("statistic")["value"] for p in (straight, turned))
    assert a["at 5"] == 93.75 and b["at 5"] == 6.25
    assert b["at 5 ci low"] == pytest.approx(100 - a["at 5 ci high"])
    assert b["at 5 ci high"] == pytest.approx(100 - a["at 5 ci low"])
    text = shown(turned)["All", "at 5"]
    assert text == f"6.3 ({b['at 5 ci low']:.1f}, {b['at 5 ci high']:.1f})"
    assert any("percentage with the event" in n for n in turned.notes)


def test_the_results_have_them_with_their_method():
    rows = draw(at=[100, 200]).results.query("group == 'Drug'").set_index("statistic")
    own = PEOPLE[PEOPLE["arm"] == "Drug"]
    want = ts.stat.kaplan_meier(own["days"], own["died"]).at([100, 200])
    for t, one in zip((100, 200), want, strict=True):
        assert rows.loc[f"at {t}", "value"] == pytest.approx(100 * one.estimate)
        assert rows.loc[f"at {t} ci low", "value"] == pytest.approx(100 * one.conf_low)
        assert rows.loc[f"at {t}", "method"] == "Kaplan-Meier"
        assert rows.loc[f"at {t} ci high", "method"] == "Kaplan-Meier, log-log"


def test_stats_chooses_among_them():
    plot = draw(at=[100, 200])
    seen = texts(plot.stats("at 200", "events")._layout_of(), "stats")
    assert seen[:2] == ["At 200 days (95% CI)", "Events / N"]
    assert "At 100 days (95% CI)" not in seen
    own = plot.stats({"at 200": "Alive at 200 days, %"})
    assert "Alive at 200 days, %" in texts(own._layout_of())
    with pytest.raises(InputError, match="'at 300' needs a time, at="):
        plot.stats("at 300")
    with pytest.raises(InputError, match="'at 12' needs a time, at="):
        draw().stats("at 12")


def test_a_table_keeps_its_times_and_its_decimals():
    table = ts.survival(PEOPLE, at=[100, 200], **SAID)
    assert "At 200 days (95% CI)" in texts(table.plot()._layout_of())
    whole = table.stats(["{event-free:.0f} ({event-free ci:.0f})"])
    text = shown(whole.plot())["Drug", "at 200"]
    assert text == in_table(whole, "At 200 days")["Drug"] and "." not in text
    wide = ts.survival(PEOPLE, at=[100, 200], across="stats", **SAID)
    assert shown(wide.plot()) == shown(table.plot())
    compared = table.compare("Placebo").p_values().plot()
    assert not faults(compared._layout_of())
    comma = table.texts(decimal_mark=",").plot()._layout_of()
    assert shown(table.plot())["Drug", "at 200"].replace(", ", "; ").replace(
        ".", ","
    ) in texts(comma)


def test_a_table_with_many_times_still_has_its_figure():
    table = ts.survival(PEOPLE, at="every 50", **SAID)
    with pytest.warns(SummaryWarning, match=r'too many .* \.stats\("at 50"'):
        plot = table.plot()
    seen = texts(plot._layout_of(), "stats")
    assert not any(t.startswith("At ") for t in seen)
    assert "At 50 days (95% CI)" in texts(plot.stats("at 50")._layout_of(), "stats")


def test_panels_and_a_group_that_is_missing_in_one():
    some = PEOPLE[~((PEOPLE["sex"] == "Men") & (PEOPLE["arm"] == "Drug"))]
    plot = draw(some, panels="sex", at=[100, 200])
    keys = {k for k, v in plot._spec.results.texts.items() if "at 100" in v}
    assert keys == {("Men", "Placebo"), ("Women", "Placebo"), ("Women", "Drug")}
    assert not faults(plot._layout_of())


@pytest.mark.parametrize(
    ("at", "says"),
    [(-3, "negative"), ([], "at= is empty"), ("soon", "is not clear"),
     (True, "must be numbers"), ([float("inf")], "must be numbers"),
     (400, "at= counts in months")],
)  # fmt: skip
def test_a_wrong_time_says_what_to_write(at, says):
    with pytest.raises(InputError, match=says):
        draw(at=at, show_in="months")
    with pytest.raises(InputError, match=says):
        ts.plot.cumulative_incidence(
            PEOPLE,
            **{**SAID, "levels": None},
            competing={"died": 2},
            at=at,
            show_in="months",
        )


def test_several_times_in_cumulative_incidence():
    data = PEOPLE.assign(end=np.where(PEOPLE["died"] == 1, 1 + PEOPLE.index % 2, 0))
    said = {**SAID, "event": {"end": 1}, "competing": {"end": 2}}
    plot = ts.plot.cumulative_incidence(data, **said, at=[1, 100, 200])
    seen = texts(plot._layout_of(), "stats")
    assert [t for t in seen if t.startswith("Until")] == [
        "Until 1 day (95% CI)", "Until 100 days (95% CI)", "Until 200 days (95% CI)",
    ]  # fmt: skip
    rows = plot.results.query("group == 'Drug'").set_index("statistic")
    own = data[data["arm"] == "Drug"]
    want = ts.stat.cumulative_incidence(own["days"], own["end"], cause=1).at([100, 200])
    for t, one in zip((100, 200), want, strict=True):
        assert rows.loc[f"at {t}", "value"] == pytest.approx(100 * one.estimate)
        assert rows.loc[f"at {t} ci low", "value"] == pytest.approx(100 * one.conf_low)
    assert "Until 200 days (95% CI)" in texts(plot.stats("at 200")._layout_of())
    with pytest.raises(InputError, match="needs a time, at="):
        plot.stats("at 5")


@pytest.mark.parametrize("word", ["times", "timepoints", "landmark"])
def test_the_word_of_another_tool_is_an_error(word):
    with pytest.raises(InputError, match="Write at="):
        draw(**{word: [100]})
