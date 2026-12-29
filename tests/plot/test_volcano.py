"""Volcano: the points against R, and names that cover nothing."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, data, from_r
from reading import check_readable, drawn, words
from scipy import stats

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot import _labels

TWO = ["Placebo", "High dose"]
MINUS = "\N{MINUS SIGN}"


def draw(events=None, column="term", groups=TWO, **more):
    more = {"compare": "Placebo", "out_of": data("people"), **more}
    levels = {"group": groups, **more.pop("levels", {})} if groups else None
    return ts.plot.volcano(
        data("effects") if events is None else events, column, id="id", by="group",
        levels=levels, **more,
    )  # fmt: skip


def points(ax):
    """What the mouse says of a symbol, then where it stands and how it looks."""
    drawn(ax.figure)
    found = {}
    for line in ax.lines:
        if (line.get_gid() or "").startswith("tip-"):
            x, y = line.get_data()
            found[line.get_gid()] = (x[0], y[0], len(x), line)
    return found


def by_event(plot):
    """Each event of the mouse texts, with the place of its symbol."""
    out = {}
    for ax in plot.pages[0].axes:
        for gid, (x, p, many, line) in points(ax).items():
            events, _, counts = plot._draft.tips[gid].partition(": ")
            events = events.split("; ")
            assert len(events) == many
            for event in events:
                out[event, counts.rpartition(" of ")[0].rpartition(", ")[0]] = (
                    x,
                    p,
                    line,
                )
    return out


def test_points_are_the_numbers_of_r():
    plot = draw()
    here = by_event(plot)
    assert len(here) == 186
    for (event, text), (x, p, line) in here.items():
        assert text.startswith("High dose")
        assert x == pytest.approx(from_r("effects", "High dose", event, "difference"))
        assert p == pytest.approx(from_r("effects", "High dose", event, "p"))
        full = line.get_markerfacecolor() != "white"
        assert full == (p < 0.05)


def test_numbers_are_the_ones_of_r():
    found = draw(groups=ARMS, measure="risk ratio").numbers
    found = found[found["effect"].gt(0) & np.isfinite(found["effect"])]
    assert len(found) > 100
    for row in found.itertuples():
        key = ("effects", row.group, row.event)
        assert row.n == from_r(*key, "n")
        assert row.percent == pytest.approx(from_r(*key, "percent"))
        assert row.effect == pytest.approx(from_r(*key, "risk ratio"))
        assert row.p == pytest.approx(from_r(*key, "p"))


def test_odds_ratios_are_the_ones_of_r():
    found = draw(measure="odds ratio", at_least="5%").numbers
    found = found[found["effect"].gt(0) & np.isfinite(found["effect"])]
    assert len(found) > 10
    for row in found.itertuples():
        want = from_r("effects", row.group, row.event, "odds ratio")
        assert row.effect == pytest.approx(want)


def test_chi_square_is_the_one_of_scipy():
    plot = draw(test="chi-square", at_least="5%")
    found = plot.numbers.dropna(subset=["p"])
    size = data("people")["group"].value_counts()
    placebo = plot.numbers[plot.numbers["group"] == "Placebo"].set_index("event")["n"]
    small = 0
    for row in found.itertuples():
        a, b = row.n, placebo[row.event]
        table = [[a, size["High dose"] - a], [b, size["Placebo"] - b]]
        want = stats.chi2_contingency(table, correction=False)
        assert row.p == pytest.approx(want.pvalue)
        small += (want.expected_freq < 5).any()
    assert small > 1
    notes = " ".join(plot.notes)
    assert "Pearson chi-square test, two-sided" in notes
    assert f"{small} comparisons with an expected count below 5" in notes


def test_small_p_values_stand_on_top():
    (ax,) = draw().pages[0].axes
    drawn(ax.figure)
    low, high = ax.get_ylim()
    assert ax.get_yscale() == "log"
    assert low > 1 > 0.0001 > high
    assert ax.get_ylabel() == "P value"
    assert [t.get_text() for t in ax.get_yticklabels()][:3] == [
        "0.0001",
        "0.001",
        "0.01",
    ]
    assert ax.get_xlabel() == "Difference to Placebo (percentage points)"
    assert "p = 0.05" in words(ax.figure)
    assert [v.get_ydata()[0] for v in ax.lines if list(v.get_xdata()) == [0, 1]] == [
        0.05
    ]


def names(ax):
    """The names beside the points, with their boxes in points."""
    renderer = drawn(ax.figure)
    dots = 72 / ax.figure.dpi
    return {
        t.get_text().replace("\n", " "): t.get_window_extent(renderer).get_points()
        * dots
        for t in ax.texts
        if t.get_visible() and t.get_text() != "p = 0.05"
    }


def test_the_smallest_p_values_have_a_name():
    plot = draw(named=3)
    want = plot.numbers.nsmallest(3, "p")["event"]
    assert set(names(plot.pages[0].axes[0])) == set(want)
    under = (plot.numbers["p"] < 0.05).sum()
    assert f"{under - 3} more events above the line without a name." in plot.notes


def test_one_name_for_events_at_one_place():
    plot = draw()
    found = names(plot.pages[0].axes[0])
    assert "HYPERHIDROSIS; SINUS BRADYCARDIA" in found
    said = {n for text in found for n in text.split("; ")}
    assert said == set(plot.numbers.loc[plot.numbers["p"] < 0.05, "event"])
    assert "without a name" not in " ".join(plot.notes)


def test_two_groups_at_one_place_give_one_name():
    people = pd.DataFrame({"id": range(90), "group": ["A", "B", "C"] * 30})
    ids = people.loc[people["group"] != "A", "id"]
    events = pd.DataFrame({"id": ids[: 2 * 15], "term": "Rash"})
    plot = draw(events, groups=None, out_of=people, compare="A")
    assert set(names(plot.pages[0].axes[0])) == {"Rash"}
    assert "2 points at 1 place." in " ".join(plot.notes)


def many_events():
    """Made-up patients with many events close to each other."""
    rng = np.random.default_rng(1)
    people = pd.DataFrame({"id": range(500), "group": ["A", "B"] * 250})
    rows = [
        (i, f"Event with a rather long name {k}")
        for k in range(60)
        for i in range(500)
        if rng.random() < 0.05 + 0.002 * k * (i % 2)
    ]
    return people, pd.DataFrame(rows, columns=["id", "term"])


@pytest.mark.parametrize("more", [{}, {"measure": "risk ratio"}, {"size": (3.6, 3.2)}])
def test_names_cover_nothing(more):
    people, events = many_events()
    plot = draw(events, groups=None, out_of=people, compare="A", named=30, **more)
    check_readable(plot)
    (ax,) = plot.pages[0].axes
    found = names(ax)
    dots = 72 / ax.figure.dpi
    frame = ax.get_window_extent().get_points() * dots
    spots = np.array(
        [ax.transData.transform((x, p)) * dots for x, p, _, _ in points(ax).values()]
    )
    leaders = [
        v.get_xydata() * 72
        for v in ax.lines
        if v.get_gid() == "leader" and v.get_visible()
    ]
    assert len(found) >= 5
    for text, box in found.items():
        assert (box[0] >= frame[0] - 1).all() and (box[1] <= frame[1] + 1).all(), text
        inside = ((spots > box[0] - 1) & (spots < box[1] + 1)).all(axis=1)
        assert not inside.any(), text
        for line in leaders:
            along = line[0] + np.linspace(0, 1, 50)[1:-1, None] * (line[1] - line[0])
            on = ((along > box[0] + 1) & (along < box[1] - 1)).all(axis=1)
            assert not on.any(), text
    for line in leaders:
        along = line[0] + np.linspace(0, 1, 50)[:, None] * (line[1] - line[0])
        near = np.hypot(*(along[:, None] - spots[None]).transpose(2, 0, 1)).min(axis=0)
        assert (near < 3).sum() == 0, "a line goes through another symbol"
    # Every name that was asked for is there or counted.
    lost = [n for n in plot.notes if n.startswith("No room for")]
    lost = int(lost[0].split()[3]) if lost else 0
    shown = sum(len(text.split("; ")) for text in found)
    under = int((plot.numbers["p"] < 0.05).sum())
    assert shown + lost == min(under, 30)


def test_a_name_stays_when_the_page_changes_its_size():
    plot = draw()
    (page,) = plot.pages
    (ax,) = page.axes
    row = plot.numbers.set_index(["event", "group"]).loc[("PRURITUS", "High dose")]
    before = names(ax)
    for size in ((7.2, 3.9), (10, 6), (5, 3.5)):
        page.set_size_inches(*size)
        after = names(ax)
        assert set(after) == set(before)
        at = ax.transData.transform((row["effect"], row["p"])) * 72 / page.dpi
        gap = at - np.clip(at, *after["PRURITUS"])
        assert np.hypot(*gap) < 12
        check_readable(plot)


def test_a_name_without_room_gets_the_first_choice(monkeypatch):
    from matplotlib.figure import Figure

    page = Figure(figsize=(120 / 72, 60 / 72), dpi=72)
    ax = page.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, 120), ylim=(0, 60))
    spots = [(76, 39), (100, 19), (108, 5)]
    texts = ("one name", "another name", "a third long name")
    ends = [_labels.Label(t, *at) for t, at in zip(texts, spots, strict=True)]
    order, found = _labels._places(ax, ends, spots)
    assert None not in found
    assert order != [0, 1, 2]
    monkeypatch.setattr(_labels, "TRIES", 1)
    assert _labels._places(ax, ends, spots)[1].count(None) == 1


def test_named_events():
    plot = draw(named=["DIARRHOEA", "PRURITUS"])
    assert set(names(plot.pages[0].axes[0])) == {"DIARRHOEA", "PRURITUS"}
    assert set(names(draw(named="DIARRHOEA").pages[0].axes[0])) == {"DIARRHOEA"}
    assert not names(draw(named=0).pages[0].axes[0])
    with pytest.raises(InputError, match=r"named=: 'PRURITIS' .* 'PRURITUS'"):
        draw(named=["PRURITIS"])
    for wrong in (-1, True, 2.5, [1]):
        with pytest.raises(InputError, match="named=: write how many"):
            draw(named=wrong)


def test_ratio_with_nobody_in_one_group():
    plot = draw(measure="risk ratio")
    (ax,) = plot.pages[0].axes
    low, high = ax.get_xlim()
    assert ax.get_xscale() == "log" and low < 1 < high
    n = plot.numbers.pivot(index="event", columns="group", values="n")
    seen = 0
    for (event, _), (x, _, line) in by_event(plot).items():
        a, b = n.loc[event, "High dose"], n.loc[event, "Placebo"]
        if a and b:
            assert line.get_marker() == "s"
            assert x == pytest.approx(
                from_r("effects", "High dose", event, "risk ratio")
            )
        else:
            assert (x, line.get_marker()) == ((high, ">") if a else (low, "<"))
            seen += 1
    assert seen > 50
    assert any("only one of the two groups has this event" in t for t in plot.notes)
    assert ax.get_xlabel() == "Risk ratio, High dose / Placebo"


def test_comparisons_without_the_event_are_counted():
    plot = draw(groups=ARMS)
    n = plot.numbers.pivot(index="event", columns="group", values="n")
    nobody = sum((n[g] + n["Placebo"] == 0).sum() for g in ARMS[1:])
    assert f"{nobody} comparisons without any subject" in " ".join(plot.notes)
    assert len(by_event(plot)) == 2 * len(n) - nobody
    assert f"{2 * len(n) - nobody} points at " in " ".join(plot.notes)
    text = words(plot.pages[0])
    assert "Low dose (N = 96)" in text and "High dose (N = 72)" in text
    assert "Placebo (N = 86)" not in text


def test_panels():
    events, people = data("effects"), data("people")
    plot = draw(panels="sex", at_least="5%")
    assert len(plot.pages[0].axes) == 2
    found = plot.numbers
    for sex in ("F", "M"):
        ids = people.loc[
            (people["sex"] == sex) & (people["group"] == "High dose"), "id"
        ]
        row = found[
            (found["panel"] == sex)
            & (found["event"] == "PRURITUS")
            & (found["group"] == "High dose")
        ]
        count = events[events["id"].isin(ids) & (events["term"] == "PRURITUS")]["id"]
        assert row["n"].item() == count.nunique()
        assert row["N"].item() == len(ids)
    check_readable(plot)


def test_lines():
    plot = draw(p_line=0.01)
    assert "p = 0.01" in words(plot.pages[0])
    assert "Full symbol: p <0.01." in plot.notes
    full = {e for (e, _), v in by_event(plot).items()
            if v[2].get_markerfacecolor() != "white"}  # fmt: skip
    rows = plot.numbers
    assert full == set(rows.loc[rows["p"] < 0.01, "event"])
    none = draw(p_line=None)
    assert not any(t.startswith("p = ") for t in words(none.pages[0]))
    assert not any("Full symbol" in t for t in none.notes)
    comma = draw(decimal_mark=",")
    assert "p = 0,05" in words(comma.pages[0])
    with pytest.raises(InputError, match="p_line="):
        draw(p_line=5)


def test_very_small_p_values():
    people = pd.DataFrame({"id": range(200), "group": ["A", "B"] * 100})
    events = pd.DataFrame({"id": range(1, 200, 2), "term": "Rash"})
    plot = draw(events, groups=None, out_of=people, compare="A")
    drawn(plot.pages[0])
    (ax,) = plot.pages[0].axes
    marks = [t.get_text() for t in ax.get_yticklabels()]
    assert 3 <= len(marks) <= 9
    assert all("10^" in m for m in marks)
    check_readable(plot)


@pytest.mark.parametrize("rows", [0, 1])
def test_nearly_no_data(rows):
    plot = draw(data("effects").query("group == 'High dose'").iloc[:rows])
    check_readable(plot)
    assert len(by_event(plot)) == rows
    assert ("No events" in words(plot.pages[0])) == (rows == 0)
    assert plot.pages[0].axes[0].get_ylim()[1] > 0.02
    assert not any("corrected" in t for t in plot.notes)


def test_eight_groups_are_readable():
    people = data("people")
    people["group"] = [f"Dose group number {i % 8 + 1}" for i in range(len(people))]
    events = data("effects").drop(columns="group")
    plot = draw(events, groups=None, out_of=people, compare="Dose group number 1")
    check_readable(plot)


def test_what_is_missing_is_an_error():
    with pytest.raises(InputError, match="group to compare with"):
        draw(compare=None)
    with pytest.raises(InputError, match="compare="):
        draw(compare="Nobody")
    with pytest.raises(InputError, match="no group can be compared"):
        draw(groups=["Placebo"])
    with pytest.raises(InputError, match="test"):
        draw(test="t test")
    with pytest.raises(InputError, match="measure"):
        draw(measure="hazard ratio")


def test_the_same_with_polars_and_from_subject_data():
    want = draw().numbers
    people = ts.subject_data(data("people"), id="id", by="group", levels={"group": TWO})
    other = people.plot.volcano(data("effects"), "term", compare="Placebo").numbers
    pd.testing.assert_frame_equal(want, other)
    events = pl.from_pandas(data("effects"))
    some = draw(events, out_of=pl.from_pandas(data("people"))).numbers
    found = [v for v in some["p"].to_list() if v is not None]
    assert found == pytest.approx(want["p"].dropna().tolist())


def test_alt_text():
    alt = draw().alt
    assert alt.startswith("Difference and p value of 186 events")
    assert "High dose against Placebo, 158 subjects" in alt
