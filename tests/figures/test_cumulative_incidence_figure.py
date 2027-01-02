"""Cumulative incidence: the drawn curves against printed SAS results, the rest counted.

The hazard ratio of Fine and Gray is checked against SAS and R in ``tests/stat``. Here:
that the figure gives the right rows to it.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._measure import plain

ROOT = Path(__file__).parents[2] / "validation"
NAMES = {1: "ALL", 2: "AML, low risk", 3: "AML, high risk"}
KINDS = list(NAMES.values())
BMT = pd.read_csv(ROOT / "data/bmt.csv")
BMT["id"] = np.arange(len(BMT)) + 1
BMT["kind"] = BMT["disease"].map(NAMES)
WORDS: dict[str, Any] = {
    "time": "days", "event": {"Relapse": {"status": 1}},
    "competing": {"death": {"status": 2}}, "time_unit": "days", "display_unit": "years",
}  # fmt: skip


def printed():
    out: dict[str, dict[str, float]] = {}
    with (ROOT / "expected/competing.csv").open() as file:
        for row in csv.DictReader(file):
            out.setdefault(row["test"], {})[row["element"]] = float(row["value"])
    return out


SAS = printed()


def draw(data=BMT, **more):
    said = {"by": "kind", "levels": {"kind": KINDS}, **WORDS}
    return ts.plot.cumulative_incidence(data, **{**said, **more})


def alone(data=BMT, **more):
    return draw(data, by=None, levels=None, **more)


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def height(x, y, at):
    """What a reader sees at this time."""
    return float(y[np.searchsorted(x, at, side="right") - 1])


def rows(plot, part="axis_table", panel=None):
    """The rows of numbers of a part, from the top: [name, number, number, ...]."""
    found: dict[int, list] = {}
    for t in plot._layout_of().texts:
        if t.part == part and panel in (None, t.panel):
            found.setdefault(round(t.y), []).append((t.x, plain(t.line)))
    return [[s for _, s in sorted(found[y])] for y in sorted(found, reverse=True)]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_the_drawn_curves_have_the_heights_that_sas_prints(engine):
    plot = draw(BMT if engine == "pandas" else pl.from_pandas(BMT)).bands()
    lines, bands = marks(plot, "lines"), marks(plot, "bands")
    assert [m.group for m in lines] == [m.group for m in bands] == KINDS
    compared = 0
    for line, band, code in zip(lines, bands, NAMES, strict=True):
        want = SAS[f"cif sas {code}"]
        for at in (0.5, 1, 1.5, 2, 4):
            share = 100 * want[f"est {at:g}"]
            assert height(line.x, line.y, at) == pytest.approx(share, abs=6e-3)
            for side, y in (("low", band.y), ("high", band.y2)):
                if (limit := want[f"{side} {at:g}"]) == limit:
                    seen = height(band.x, y, at)
                    assert seen == pytest.approx(100 * limit, abs=6e-3)
                    compared += 1
    assert compared >= 24
    kind = pd.DataFrame if engine == "pandas" else pl.DataFrame
    assert isinstance(plot.numbers, kind) and isinstance(plot.results, kind)
    assert faults(plot._layout_of()) == []


def test_the_test_of_gray_has_its_own_line():
    plot = draw()
    assert "Gray's test: p = 0.003" in texts(plot._layout_of())  # SAS: 0.0026
    assert "Gray's test: overall comparison of all groups." in plot.notes
    (row,) = plot.results[plot.results["statistic"] == "p-value"].to_dict("records")
    assert round(row["value"], 4) == 0.0026
    assert (row["group"], row["text"], row["method"]) == ("All", "0.003", "Gray's test")
    for other in (draw().add_stats("events"), draw().add_stats(visible=False), alone()):
        assert "Gray" not in " ".join([*texts(other._layout_of()), *other.notes])


def test_the_test_of_gray_can_stand_in_the_plot_and_get_another_name():
    page = draw().add_stats({"p-value": "Gray"}, loc="lower right")._layout_of()
    (seen,) = [t for t in page.texts if plain(t.line) == "Gray: p = 0.003"]
    x, y = seen.corners.mean(axis=0)
    plot = page.plots[0]
    assert plot.left < x < plot.left + plot.wide
    assert plot.bottom < y < plot.bottom + plot.high


def test_the_statistics_count_the_events_and_say_the_share_at_a_time():
    seen = rows(draw(times=1), "add_stats")
    assert seen[0] == ["Events / N", "Competing", "Until 1 year (95% CI)"]
    for (code, _), row in zip(NAMES.items(), seen[1:], strict=False):
        own = BMT[BMT["disease"] == code]
        assert row[0] == f"{(own['status'] == 1).sum()} / {len(own)}"
        assert row[1] == str((own["status"] == 2).sum())
    counts = draw().results.query("group == 'ALL'").set_index("statistic")["value"]
    own = BMT[BMT["kind"] == "ALL"]["status"]
    for name, code in (("events", 1), ("competing", 2), ("censored", 0)):
        assert counts[name] == (own == code).sum(), name
    assert counts["subjects"] == len(own)
    # SAS prints 0.2380 (0.1164, 0.3836) and 0.0741 (0.0234, 0.1646).
    assert [r[2] for r in seen[1:3]] == ["23.8% (11.6, 38.4)", "7.4% (2.3, 16.5)"]
    comma = draw(times=1).formats(decimal_mark=",")
    assert "23,8% (11,6; 38,4)" in texts(comma._layout_of())
    assert "Until 2 years (90% CI)" in texts(draw(times=2, confidence=0.9)._layout_of())


def test_a_time_after_the_last_subject_is_not_estimable():
    plot = draw(times=6)  # nobody of the first group was followed for 6 years
    assert BMT[BMT["disease"] == 1]["days"].max() < 6 * 365.25
    cells = [r[2] for r in rows(plot, "add_stats")[1:4]]
    assert cells[0] == "NE" and all("%" in c for c in cells[1:])
    assert plot.notes[-1] == "Abbreviation: NE, not estimable."
    assert not any("NE" in note for note in draw(times=1).notes)


def test_a_comparison_gives_the_ratio_and_the_test_of_each_pair():
    plot = draw().add_comparison("hazard ratio (ci)", "p-value", reference="ALL")
    ref = BMT[BMT["kind"] == "ALL"]
    found = plot.results[plot.results["versus"] == "ALL"]
    assert {*found["group"]} == {*KINDS[1:]}
    for name in KINDS[1:]:
        two = pd.concat([BMT[BMT["kind"] == name], ref])
        here = found[found["group"] == name].set_index("statistic")["value"]
        treated = (two["kind"] == name).astype(int)
        years = two["days"] / 365.25
        want = ts.stat.fine_gray(years, two["status"], treated)
        assert here["hazard ratio"] == pytest.approx(want.estimate)
        assert here["hazard ratio ci low"] == pytest.approx(want.conf_low)
        assert here["hazard ratio ci high"] == pytest.approx(want.conf_high)
        p = ts.stat.gray_test(years, two["status"], treated).p_value
        assert here["p-value"] == pytest.approx(p)
    seen = rows(plot, "add_stats")
    assert seen[0][-2:] == ["Hazard ratio (95% CI)", "p-value"]
    assert seen[1][-1] == "Reference" and seen[2][-2:] == ["0.44 (0.19, 1.02)", "0.055"]
    assert "Gray's test:" not in " ".join(texts(plot._layout_of(), "add_stats"))
    assert any("Fine-Gray" in n for n in plot.notes)
    assert any("Fine-Gray" in n for n in plot.add_stats("events").notes)
    assert not any("Fine-Gray" in n for n in plot.add_stats(visible=False).notes)


def test_a_higher_ratio_belongs_to_the_higher_curve():
    """Nobody is lost before the end, so the direction can be counted."""
    data = pd.DataFrame(
        {"t": [*range(1, 21)] * 2, "g": ["few"] * 20 + ["many"] * 20,
         "s": [1, 2, 2, 2] * 5 + [1, 1, 1, 2] * 5}
    )  # fmt: skip
    said = {"time": "t", "event": {"s": 1}, "competing": {"s": 2}, "by": "g"}
    results = (
        ts.plot.cumulative_incidence(data, **said)
        .add_comparison("hazard ratio (ci)", "p-value", reference="few")
        .results
    )
    ratio = results[results["statistic"] == "hazard ratio"]
    assert [*ratio["group"]] == ["many"] and ratio["value"].item() > 1


def test_numbers_below_equal_a_count():
    at = [0, 1, 2, 5]
    plot = draw().axis_table("at risk", "events", "competing", "censored", at=at)
    want = []
    for status in (None, 1, 2, 0):
        for code, name in NAMES.items():
            own = BMT[BMT["disease"] == code]
            years = own["days"] / 365.25
            here = [(years >= t) if status is None else (years <= t) for t in at]
            if status is not None:
                here = [h & (own["status"] == status) for h in here]
            want.append([name, *(str(int(h.sum())) for h in here)])
    assert [r for r in rows(plot) if len(r) > 1] == want
    assert [r[0] for r in rows(plot) if len(r) == 1] == [
        "Number at risk", "Cumulative events", "Cumulative competing events",
        "Cumulative censored",
    ]  # fmt: skip


def test_the_other_event_and_the_rest_make_everybody():
    """Nobody is censored before 500 days in this part, so shares are plain counts."""
    early = BMT[(BMT["status"] > 0) | (BMT["days"] > 500)]
    plot = alone(early, competing_curves=True)
    one, two = marks(plot, "lines")
    for days in (50, 200, 499):
        for line, status in ((one, 1), (two, 2)):
            had = ((early["days"] <= days) & (early["status"] == status)).mean()
            seen = height(line.x, line.y, days / 365.25)
            assert seen == pytest.approx(100 * had)
    assert one.own["linestyle"] != two.own["linestyle"]
    assert one.own["linewidth"] > two.own["linewidth"]
    page = plot._layout_of()
    assert [k for k in texts(page, "legend") if k] == ["Relapse", "death"]
    assert "With the event (%)" in texts(page) and faults(page) == []


def test_both_kinds_of_curves_need_the_legend_and_give_a_name_once():
    page = draw(competing_curves=True)._layout_of()
    keys = texts(page, "legend")
    assert [*KINDS, "Relapse", "death"] == [k for k in keys if k]
    named = draw(competing_curves=True).legend("lines")._layout_of()
    for kind in KINDS:
        assert texts(named).count(kind) == 1 + 1 + 1  # line, at risk, statistics


def test_panels_are_the_same_as_alone():
    both = draw(panels="male")
    for i, value in enumerate((0, 1)):
        one = draw(BMT[BMT["male"] == value])
        for a, b in zip(marks(both, "lines", i), marks(one, "lines"), strict=True):
            assert np.array_equal(a.x, b.x) and np.array_equal(a.y, b.y)
        (p,) = [t for t in texts(one._layout_of()) if t.startswith("Gray's test: p")]
        assert p in texts(both._layout_of())
    assert faults(both._layout_of()) == []
    assert len({(p.y.scale.low, p.y.scale.high) for p in both._layout_of().plots}) == 1


def test_the_axis_is_as_long_as_what_is_shown():
    def top(plot):
        return plot._layout_of().plots[0].y.scale.high

    share = max(m.y.max() for m in marks(draw(), "lines"))
    assert share < top(draw()) < 1.1 * share
    limits = draw().bands()
    assert top(limits) >= max(np.nanmax(m.y2) for m in marks(limits, "bands"))
    bars = draw().error_bars(times=[1, 4])
    assert top(bars) >= max(m.y2.max() for m in marks(bars, "error_bars"))
    assert top(draw().bands(visible=False)) == top(draw())
    rare = alone(BMT.assign(status=np.where(BMT.index == 3, 1, 2)))
    assert top(rare) >= 5  # one event in 137 is no steep curve


def test_intervals_stand_at_their_times():
    plot = draw(confidence=0.9).error_bars(times=[1, 4])
    numbers = plot.numbers
    last = numbers[numbers["time"] <= 4].groupby("group").last()
    for m in marks(plot, "error_bars"):
        assert [*m.x] == [1, 4]
        want = 100 * last.loc[m.group]
        assert (m.y[1], m.y2[1]) == pytest.approx((want["conf_low"], want["conf_high"]))
    assert "Vertical bars = 90% CI at 1 and 4 years." in plot.notes
    assert "Aalen-Johansen estimates with 90% CI (log-log method)." in plot.notes
    assert "Aalen-Johansen estimates." in draw().notes


def test_who_was_lost_is_marked_only_if_asked():
    assert marks(draw(), "censored") == []
    plot = draw().censored()
    for m in marks(plot, "censored"):
        own = BMT[(BMT["kind"] == m.group) & (BMT["status"] == 0)]
        assert sorted(m.x) == pytest.approx(sorted((own["days"] / 365.25).unique()))
    assert "Censored" in texts(plot._layout_of())


def test_from_subject_data_and_who_is_not_shown():
    ends = BMT.drop(columns="kind").copy()
    ends.loc[0, "days"] = np.nan
    ends = ends.iloc[:-2]
    subjects = ts.subject_data(
        BMT[["id", "kind"]], id="id", by="kind", levels={"kind": KINDS}
    )
    plot = subjects.plot.cumulative_incidence(ends, **WORDS)
    at_zero = plot.numbers.drop_duplicates("group")["at_risk"]
    assert [*at_zero] == [37, 54, 43]
    assert "Excluded: 1 subject with missing time." in plot.notes
    lost = "No time: 1 in ALL, 2 in AML, high risk."
    assert f"Percentages are based on subjects with a time. {lost}" in plot.notes


def test_an_empty_status_is_told():
    """It counts as last seen without an event, and the reader must know that."""
    said = "Counted as censored: {} with missing event status."
    ends = BMT.assign(status=BMT["status"].astype(float))
    assert not any("missing" in note for note in draw(ends).notes)
    ends.loc[[0, 1], "status"] = np.nan
    assert said.format("2 subjects") in draw(ends).notes
    ends.loc[1, "status"] = 2
    assert said.format("1 subject") in draw(ends).notes
    assert said.format("1 subject") in draw(ends, event={"status": 1}).notes
    two = BMT.assign(died=(BMT["status"] == 2).astype(int), status=BMT["status"] == 1)
    two["status"] = two["status"].astype(float).where(two["died"] == 0)
    plot = draw(two, event={"status": 1}, competing={"died": 1})
    assert not any("missing" in note for note in plot.notes), "died, so it is known"
    empty = BMT.assign(status=BMT["status"].astype(float).replace(0, np.nan))
    plot = draw(empty, empty="no")
    assert not any("missing" in note for note in plot.notes)
    pd.testing.assert_frame_equal(plot.numbers, draw().numbers)


def test_a_shorter_axis_says_what_is_lost():
    plot = draw().x_axis(limits=(0, 1))
    assert "Outside the range of the axes: a part of the lines." in plot.notes


def test_names_of_the_events():
    assert "Relapse (%)" in texts(draw()._layout_of())
    plain_ = draw(event={"status": 1}, competing={"status": 2})
    assert "With the event (%)" in texts(plain_._layout_of())
    assert not any("Competing event" in n for n in plain_.notes)
    two = BMT.assign(status=BMT["status"].where(BMT.index % 2 == 0, BMT["status"] * 2))
    several = draw(two, competing={"death": {"status": 2}, "transplant": {"status": 4}})
    assert "Competing event: death or transplant." in several.notes
    label = draw(labels={"days": "Time since transplant"})
    assert "Time since transplant (years)" in texts(label._layout_of())


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"event": None}, "write the variable and the value"),
        ({"competing": None}, r"the right figure is ts\.plot\.survival"),
        ({"competing": {"status": [1, 2]}}, "Only one event can be the first"),
        ({"event": {"A": {"status": 1}, "B": {"status": 2}}}, "one event"),
        ({"event": {"A": {"status": 1}, "status": 2}}, "for all events, or for none"),
        ({"competing": {"status": 3}, "event": {"state": 1}}, "Did you mean 'status'"),
        ({"competing": {"state": 1}}, "Did you mean 'status'"),
        ({"time": None}, "name the variables"),
        ({"time": "day"}, "Did you mean 'days'"),
        ({"times": "a"}, "is not clear"),
        ({"times": -1}, "a time is negative"),
        ({"display_unit": "yeers"}, "must be one of 'days', 'weeks'"),
        ({"empty": "yes"}, "empty= must be one of 'no'"),
        ({"panels": "mal"}, "panels=: there is no variable 'mal'"),
        ({"confidence": 95}, "confidence"),
    ],
)
def test_what_does_not_fit_stops_with_help(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


@pytest.mark.parametrize(
    ("word", "more", "says"),
    [
        ("incidence", {}, "needs a time, times=12"),
        ("hazard ratio", {}, r"needs a comparison\. Write \.add_comparison"),
        ("p-value", {"by": None, "levels": None}, "needs groups, by="),
        ("median", {}, "is not known here"),
    ],
)
def test_a_statistic_says_what_it_needs(word, more, says):
    with pytest.raises(InputError, match=says):
        draw(**more).add_stats(word).notes  # noqa: B018


def test_two_rows_of_a_subject_and_negative_times():
    with pytest.raises(InputError, match=r"subject '1' has 2 values.*panels="):
        draw(pd.concat([BMT, BMT.head(1)]), id="id")
    with pytest.raises(InputError, match="negative"):
        draw(BMT.assign(days=BMT["days"].where(BMT["id"] > 1, -5)))


def test_added_groups_have_a_curve_of_all_their_subjects():
    risk = KINDS[1:]
    levels = {"kind": and_joined(KINDS, "Any AML", risk)}
    plot = draw(total="Everybody", levels=levels)
    numbers = plot.numbers
    for name, own in [("Everybody", BMT), ("Any AML", BMT[BMT["kind"].isin(risk)])]:
        here = numbers[numbers["group"] == name]
        assert [*here["incidence"]] == [*alone(own).numbers["incidence"]]
    # Gray's test compares the groups of the data. An added group shares subjects.
    assert "Gray's test: p = 0.003" in texts(plot._layout_of())
    pairs = draw(total="Everybody", levels=levels).add_comparison(
        "hazard ratio (ci)", "p-value", reference="ALL"
    )
    results = pairs.results
    ratios = results[results["statistic"] == "hazard ratio"]
    assert [*ratios["group"]] == [*KINDS[1:], "Any AML"]
    note = "Not compared with ALL, because of common subjects: Everybody."
    assert note in pairs.notes and note not in pairs.add_stats(visible=False).notes


def test_the_band_goes_on_to_the_end_of_the_curve():
    """When everybody had the event, the last limits hold until then."""
    data = pd.DataFrame(
        {
            "t": [*range(1, 13)] * 2, "s": [1] * 12 + [1, 2] * 6,
            "g": ["A"] * 12 + ["B"] * 12,
        }
    )  # fmt: skip
    said: dict[str, Any] = {"time": "t", "event": {"s": 1}, "competing": {"s": 2}}
    plot = ts.plot.cumulative_incidence(data, **said, by="g").bands()
    for band in marks(plot, "bands"):
        assert band.x[-1] == 12 and band.y[-1] == band.y[-1]


@pytest.mark.parametrize("groups", [1, 5, 12])
@pytest.mark.parametrize("width", [3.5, 7])
def test_odd_data_can_be_read(groups, width):
    rng = np.random.default_rng(groups)
    names = [f"Group {i} with a rather long name" for i in range(groups)]
    data = pd.DataFrame(
        {
            "t": rng.exponential(20, 40 * groups).round(1), "g": names * 40,
            "s": rng.choice([0, 1, 2], 40 * groups),
        }
    )  # fmt: skip
    said = {"time": "t", "event": {"s": 1}, "competing": {"s": 2}, "by": "g"}
    said |= {"times": 10, "time_unit": "months"}
    plot = ts.plot.cumulative_incidence(data, **said).layout(width=width)
    assert faults(plot._layout_of()) == []


def test_one_subject_nobody_and_no_event():
    said = {"by": None, "levels": None}
    with pytest.warns(SummaryWarning, match="never holds"):
        one = draw(BMT[BMT["status"] == 2].head(1), **said)
    assert [*one.numbers["incidence"]] == [0, 0]
    assert faults(one._layout_of()) == []
    with pytest.warns(SummaryWarning):
        nobody = draw(BMT.head(0))
    assert "No values" in texts(nobody._layout_of())
    assert "Events / N" not in texts(nobody._layout_of())
    assert not any("Aalen" in n for n in nobody.notes)
