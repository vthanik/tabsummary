"""Competing events: the drawn curves against printed SAS results, the rest counted."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reading import check_readable, drawn, words

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot.cumulative_incidence import cumulative_incidence

ROOT = Path(__file__).parents[2] / "validation"
NAMES = {1: "ALL", 2: "AML, low risk", 3: "AML, high risk"}
BMT = pd.read_csv(ROOT / "data/bmt.csv")
BMT["id"] = np.arange(len(BMT)) + 1
BMT["kind"] = BMT["disease"].map(NAMES)
WORDS: dict[str, Any] = {
    "time": "days", "event": {"Relapse": {"status": 1}},
    "competing": {"death": {"status": 2}}, "time_unit": "days", "show_in": "years",
}  # fmt: skip
ORDER = {"kind": list(NAMES.values())}


def printed() -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    with (ROOT / "expected/competing.csv").open() as file:
        for row in csv.DictReader(file):
            out.setdefault(row["test"], {})[row["element"]] = float(row["value"])
    return out


SAS = printed()


def draw(data: Any = BMT, **more: Any) -> Any:
    return cumulative_incidence(
        data, **{"by": "kind", "levels": ORDER, **WORDS, **more}
    )


def curves(ax: Any) -> list[Any]:
    return [x for x in ax.lines if x.get_drawstyle() == "steps-post"]


def height(line: Any, at: float) -> float:
    """What a reader sees at this time."""
    x, y = line.get_data()
    return float(y[np.searchsorted(x, at, side="right") - 1])


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_the_drawn_curves_have_the_heights_that_sas_prints(engine: str) -> None:
    plot = draw(BMT if engine == "pandas" else pl.from_pandas(BMT), bands=True)
    lines = curves(plot.axes)
    assert len(lines) == 3
    for line, band, group in zip(lines, plot.axes.collections, NAMES, strict=True):
        want = SAS[f"cif sas {group}"]
        corners = band.get_paths()[0].vertices
        for at in (0.5, 1, 1.5, 2, 4):
            assert height(line, at) == pytest.approx(
                100 * want[f"est {at:g}"], abs=6e-3
            )
            low = want[f"low {at:g}"]
            here = corners[np.abs(corners[:, 0] - at).argsort()]
            if low == low:  # the edge of the band stands at this height somewhere
                gaps = np.abs(here[:, 1] - 100 * low)
                assert gaps.min() < 6e-3
    assert len({str(x.get_linestyle()) + str(x._dash_pattern) for x in lines}) == 3
    check_readable(plot)


def test_the_test_of_gray_stands_above_the_plot() -> None:
    plot = draw()
    assert plot.axes.get_title(loc="right") == "Gray's test: p = 0.003"  # SAS: 0.0026
    assert "death as competing event" in " ".join(plot.notes)
    assert "Gray" not in " ".join(words(draw(test=False).figure))
    assert "Gray" not in " ".join(words(draw(by=None, levels=None).figure))


def test_the_legend_counts_the_events_and_says_the_share_at_a_time() -> None:
    seen = words(draw(at=1).figure)
    for code, name in NAMES.items():
        own = BMT[BMT["disease"] == code]
        assert name in seen
        assert f"{(own['status'] == 1).sum()} / {len(own)}" in seen
        assert str((own["status"] == 2).sum()) in seen
    # SAS prints 0.2380 (0.1164, 0.3836) and 0.0741 (0.0234, 0.1646).
    assert "23.8% (11.6, 38.4)" in seen and "7.4% (2.3, 16.5)" in seen
    assert "Until 1 years (95% CI)" not in seen and "Until 1 year (95% CI)" in seen
    assert "NE" in words(draw(at=20).figure)
    assert "23,8% (11,6; 38,4)" in words(draw(at=1, decimal_mark=",").figure)


def test_numbers_at_risk_equal_a_count() -> None:
    plot = draw(numbers_below=["at risk", "events"])
    renderer = drawn(plot.figure)
    ax = plot.axes
    floor = ax.xaxis.get_tightbbox(renderer).y0
    rows: dict[int, list[tuple[float, int]]] = {}
    for t in ax.texts:
        box = t.get_window_extent(renderer)
        if box.y1 < floor and t.get_text().isdigit():
            rows.setdefault(round(box.y0), []).append((box.x0, int(t.get_text())))
    have = [[n for _, n in sorted(rows[y])] for y in sorted(rows, reverse=True)]
    ticks = [t for t in ax.get_xticks() if t <= ax.get_xlim()[1]]
    want = []
    for relapsed in (False, True):
        for code in NAMES:
            own = BMT[BMT["disease"] == code]
            years = own["days"] / 365.25
            if relapsed:
                gone = own["status"] == 1
                want.append([int((gone & (years <= t)).sum()) for t in ticks])
            else:
                want.append([int((years >= t).sum()) for t in ticks])
    assert have == want


def test_the_other_event_and_the_rest_make_everybody() -> None:
    """Nobody is censored before 500 days in this part, so shares are plain counts."""
    early = BMT[(BMT["status"] > 0) | (BMT["days"] > 500)]
    plot = draw(early, by=None, levels=None, competing_curves=True)
    one, two = curves(plot.axes)
    for days in (50, 200, 499):
        for line, status in ((one, 1), (two, 2)):
            had = ((early["days"] <= days) & (early["status"] == status)).mean()
            assert height(line, days / 365.25) == pytest.approx(100 * had)
    assert one.get_linewidth() > 1.5 * two.get_linewidth()
    assert {"Relapse", "death", "All"} <= set(words(plot.figure))
    check_readable(plot)


def test_small_figures_are_the_same_as_alone() -> None:
    both = draw(panels="male")
    for ax, value in zip(both.axes, (0, 1), strict=True):
        alone = draw(BMT[BMT["male"] == value])
        for a, b in zip(curves(ax), curves(alone.axes), strict=True):
            assert np.array_equal(a.get_xydata(), b.get_xydata())
        p = alone.axes.get_title(loc="right").split("p ")[1]
        assert f"{value} p {p}" in " ".join(both.notes)
    check_readable(both)


def test_from_subject_data_and_who_is_not_shown() -> None:
    people = BMT[["id", "kind"]]
    ends = BMT.drop(columns="kind").copy()
    ends.loc[0, "days"] = np.nan
    ends = ends.iloc[:-2]
    subjects = ts.subject_data(people, id="id", by="kind", levels=ORDER)
    plot = subjects.plot.cumulative_incidence(ends, **WORDS)
    assert plot.notes[0] == (
        "3 of 137 subjects are not shown: 2 with no row in the data, "
        "1 with missing time."
    )
    assert plot.numbers.drop_duplicates("group")["at_risk"].sum() == 134


def test_an_empty_status_is_told() -> None:
    """It counts as last seen without an event, and the reader must know that."""
    said = "Counted as censored: {} with missing event status."
    ends = BMT.assign(status=BMT["status"].astype(float))
    assert not any("missing" in note for note in draw(ends).notes)
    ends.loc[[0, 1], "status"] = np.nan
    assert said.format("2 subjects") in draw(ends).notes
    ends.loc[1, "status"] = 2
    assert said.format("1 subject") in draw(ends).notes
    named = {"Relapse": {"status": 1}}
    assert said.format("1 subject") in draw(ends, event=named).notes
    two = BMT.assign(died=(BMT["status"] == 2).astype(int), status=BMT["status"] == 1)
    two["status"] = two["status"].astype(float).where(two["died"] == 0)
    plot = draw(two, event={"status": 1}, competing={"died": 1})
    assert not any("missing" in note for note in plot.notes), "died, so it is known"


def test_a_shorter_axis_says_what_is_lost() -> None:
    plot = draw(x_axis={"max": 1})
    late = ((BMT["status"] == 1) & (BMT["days"] > 365.25)).sum()
    assert f"Not shown: {late} events after 1." in plot.notes


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"event": None}, "write the column and the value"),
        ({"competing": None}, "the right figure is survival"),
        ({"competing": {"status": [1, 2]}}, "Only one event can be the first"),
        ({"event": {"A": {"status": 1}, "B": {"status": 2}}}, "one event"),
        ({"event": {"A": {"status": 1}, "status": 2}}, "for all events, or for none"),
        ({"time": None}, "name a column with time="),
        ({"time": "day"}, "Did you mean 'days'"),
        ({"at": "a"}, "write one time"),
        ({"show_in": "yeers"}, "Did you mean 'years'"),
        ({"marks": {}}, "has no meaning"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_two_rows_of_a_subject_and_negative_times() -> None:
    with pytest.raises(InputError, match=r"has 2 rows\. Choose one"):
        draw(pd.concat([BMT, BMT.head(1)]), id="id")
    with pytest.raises(InputError, match="negative in 1 rows"):
        draw(BMT.assign(days=BMT["days"].where(BMT["id"] > 1, -5)))


@pytest.mark.parametrize("groups", [1, 5, 8])
def test_odd_data_can_be_read(groups: int) -> None:
    rng = np.random.default_rng(groups)
    names = [f"Group {i} with a rather long name" for i in range(groups)]
    data = pd.DataFrame(
        {
            "t": rng.exponential(20, 40 * groups).round(1), "g": names * 40,
            "s": rng.choice([0, 1, 2], 40 * groups),
        }
    )  # fmt: skip
    said = {"time": "t", "event": {"s": 1}, "competing": {"s": 2}, "by": "g", "at": 10}
    check_readable(cumulative_incidence(data, **said))
    with pytest.warns(SummaryWarning, match="never holds"):
        one = cumulative_incidence(data.head(1).assign(s=2), **said)
    assert list(one.numbers["incidence"]) == [0, 0]
    check_readable(one)


def test_the_numbers_of_the_legend_can_be_chosen() -> None:
    whole = draw(at=365).pages[0].sections[0]
    some = draw(at=365, legend_numbers=["at", "events"]).pages[0].sections[0]
    assert some.heads == ("", whole.heads[3], whole.heads[1])
    assert some.entries[0].cells == tuple(whole.entries[0].cells[i] for i in (2, 0))
    names = draw(legend_numbers=False).pages[0].sections[0]
    assert not names.heads and not names.entries[0].cells
    with pytest.raises(InputError, match=r"'at' needs at="):
        draw(legend_numbers="at")


def test_the_words_of_survival_work_here_too() -> None:
    named = draw(time={"days": "Time to the first event"}, time_unit=None, show_in=None)
    assert "Time to the first event" in words(named.figure)
    ends = BMT.assign(status=BMT["status"].astype(float).replace(0, np.nan))
    plot = draw(ends, empty="no")
    assert not any("missing" in note for note in plot.notes)
    pd.testing.assert_frame_equal(plot.numbers, draw().numbers)
    with pytest.raises(InputError, match="empty= must be one of 'no'"):
        draw(empty="yes")


def test_the_band_goes_on_to_the_end_of_the_curve() -> None:
    """When everybody had the event, the last limits hold until then."""
    data = pd.DataFrame(
        {
            "t": [*range(1, 13)] * 2, "s": [1] * 12 + [1, 2] * 6,
            "g": ["A"] * 12 + ["B"] * 12,
        }
    )  # fmt: skip
    said: dict[str, Any] = {"time": "t", "event": {"s": 1}, "competing": {"s": 2}}
    plot = cumulative_incidence(data, **said, by="g", bands=True)
    for band in plot.axes.collections:
        assert band.get_paths()[0].vertices[:, 0].max() == 12


def test_added_groups_have_a_curve_of_all_their_subjects() -> None:
    risk = [NAMES[2], NAMES[3]]
    plot = draw(total="Everybody", pool={"Any AML": risk})
    rows = plot.numbers
    for name, own in [("Everybody", BMT), ("Any AML", BMT[BMT["kind"].isin(risk)])]:
        alone = draw(own, by=None, levels=None).numbers
        here = rows[rows["group"] == name]
        assert here["incidence"].tolist() == alone["incidence"].tolist()
    # Gray's test compares the groups of the data. An added group shares subjects.
    (said,) = [n for n in plot.notes if "Gray" in n]
    assert said in draw().notes


def test_the_dictionary_of_the_legend_holds_the_headings() -> None:
    heads = draw(legend_numbers={"events": "Relapses / N"})._draft.sections[0].heads
    assert "Relapses / N" in heads and "Events / N" not in heads
