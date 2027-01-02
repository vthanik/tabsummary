"""What is the same in the three figures of a time to an event."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._measure import plain

RNG = np.random.default_rng(8)
N = 90
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": ["A", "B", "C"] * (N // 3),
        "sex": ["Women", "Men"] * (N // 2),
        "days": RNG.integers(5, 300, N),
        "end": RNG.choice([0, 1, 2], N),
    }
)
NAMES = ["survival", "cumulative_incidence", "hazard"]
every = pytest.mark.parametrize("name", NAMES)


def draw(name, data=PEOPLE, **more):
    words = {"time": "days", "event": {"end": 1}, "id": "id", "by": "arm"}
    if name == "cumulative_incidence":
        words["competing"] = {"end": 2}
    return getattr(ts.plot, name)(data, **{**words, **more})


def said(plot, part=""):
    return texts(plot._layout_of(), part)


def below(plot):
    """The rows below: their heights, and in each the places and the texts."""
    found: dict[int, list] = {}
    for t in plot._layout_of().texts:
        if t.part == "axis_table":
            found.setdefault(round(t.y), []).append((t.x, plain(t.line)))
    return {y: sorted(found[y]) for y in sorted(found, reverse=True)}


@every
def test_the_numbers_below_are_a_count(name):
    at = [0, 100, 200]
    plot = draw(name).axis_table("at risk", "events", "censored", at=at)
    rows = [[s for _, s in r] for r in below(plot).values()]
    # In `survival` and `hazard` a competing event is no event: last seen.
    lost = [0] if name == "cumulative_incidence" else [0, 2]
    gone = {"events": [1], "censored": lost}
    want = []
    for word in ("at risk", "events", "censored"):
        for arm in "ABC":
            own = PEOPLE[PEOPLE["arm"] == arm]
            want.append([arm])
            for t in at:
                here = own["days"] >= t
                if word != "at risk":
                    here = (own["days"] <= t) & own["end"].isin(gone[word])
                want[-1].append(str(int(here.sum())))
    assert [r for r in rows if len(r) > 1] == want


@every
def test_a_dictionary_gives_the_headings(name):
    words = {"at risk": "Still followed", "events": "Events so far"}
    shown = said(draw(name).axis_table(words))
    assert {*words.values()} <= {*shown}
    assert not {"Number at risk", "Cumulative events"} & {*shown}
    with pytest.raises(InputError, match="is not known"):
        draw(name).axis_table({"at rsk": "Followed"})


@every
@pytest.mark.parametrize("word", ["events", "censored"])
def test_a_second_number_stands_in_brackets(name, word):
    def cells(plot):
        return [[s for _, s in r][1:] for r in below(plot).values() if len(r) > 1]

    two = cells(draw(name).axis_table("at risk", word, at=[0, 100, 200]))
    one = draw(name).axis_table(f"at risk ({word})", at=[0, 100, 200])
    assert f"Number at risk (cumulative {word})" in said(one)
    assert cells(one) == [
        [f"{a} ({b})" for a, b in zip(risk, more, strict=True)]
        for risk, more in zip(two[:3], two[3:], strict=True)
    ]


@every
def test_the_numbers_stand_at_equal_distances(name):
    plot = draw(name).axis_table("at risk (events)", at=[*range(0, 241, 60)])
    rows = [r for r in below(plot).values() if len(r) > 2]
    assert len(rows) == 3
    for row in rows:
        steps = [b - a for (a, _), (b, _) in pairwise(row[1:])]
        assert max(steps) - min(steps) < 4  # the first may move away from its name
    assert faults(plot._layout_of()) == []


@every
@pytest.mark.parametrize("panels", [None, "sex"])
def test_names_with_two_lines_have_room(name, panels):
    two = {"arm": {"Placebo": "A", "Drug\n54 mg": "B", "Drug\n81 mg": "C"}}
    plot = draw(name, levels=two, panels=panels).axis_table("at risk", "events")
    assert faults(plot._layout_of()) == []
    assert "54 mg" in said(plot, "axis_table")


@every
def test_one_group_needs_no_name_below(name):
    plot = draw(name, by=None).axis_table("at risk", "events")
    assert {"Number at risk", "Cumulative events"} <= {*said(plot)}
    assert "All" not in said(plot, "axis_table")


@every
def test_a_group_keeps_its_look_when_another_is_left_out(name):
    def looks(plot):
        found = {e.group: e.own for e in plot._spec.entries if e.group}
        return {g: (o["color"], str(o["linestyle"])) for g, o in found.items()}

    whole = looks(draw(name))
    assert len({*whole.values()}) == 3
    assert looks(draw(name, where={"arm": ["B", "C"]})) == {
        g: whole[g] for g in ("B", "C")
    }


@every
@pytest.mark.parametrize("more", [{}, {"by": None}, {"panels": "sex"}])
def test_the_usual_figure_can_be_read(name, more):
    plot = draw(name, time_unit="days", display_unit="months", **more)
    assert faults(plot._layout_of()) == []
    assert "Time (months)" in said(plot)
    last = [n for n in plot.notes if not n.startswith("Abbreviation")][-1]
    assert last == "1 month = 30.4375 days."


@every
def test_the_label_of_the_time(name):
    for more in ({"time": {"days": "Overall"}}, {"labels": {"days": "Overall"}}):
        assert "Overall (days)" in said(draw(name, time_unit="days", **more))


@every
def test_a_unit_of_the_user(name):
    assert "Time (cycles)" in said(draw(name, time_unit="cycles"))


@every
def test_no_estimate_changes_with_the_look(name):
    first = draw(name)
    new = (
        first.x_axis(limits=(0, 50))
        .replace_text({"A": "Control"})
        .group("B", visible=False)
    )
    pd.testing.assert_frame_equal(first.numbers, new.numbers)
    assert "Control" in said(new) and "A" not in said(new)


@every
def test_only_the_values_have_light_lines(name):
    page = draw(name)._layout_of()
    grid = [s for s in page.strokes if s.part == "grid"]
    assert grid and all(s.y == s.y2 for s in grid)


@every
@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"where": {"days": ">1000"}}, "where=: no rows are left"),
        ({"time": "day"}, "Did you mean 'days'"),
        ({"time": "seen"}, "date"),
        ({"time": "arm"}, "must be numeric"),
        ({"data": None}, "give your data first"),
        ({"event": None}, "event="),
        ({"time_unit": "dais", "display_unit": "weeks"}, "time_unit"),
        ({"display_unit": "months"}, "time_unit="),
        ({"confidence": 95}, "confidence"),
    ],
)
@pytest.mark.filterwarnings("ignore:event=. end never holds 1")
def test_what_does_not_fit_stops_with_help(name, more, says):
    data = PEOPLE.assign(seen=pd.Timestamp("2024-01-01"))
    more = {"data": data, "levels": {"arm": ["A", "B", "C"]}, **more}
    with pytest.raises(InputError, match=says):
        draw(name, **more)
