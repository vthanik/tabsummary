"""Radar plot: how far out each corner is, and the percent that it shows."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, plain, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / f"{name}.csv")


PEOPLE, EVENTS = read("plot_people"), read("plot_effects")
SAID = {"id": "id", "by": "group", "subject_data": PEOPLE, "levels": {"group": ARMS}}


def draw(**more):
    return ts.plot.radar(EVENTS, "term", **{"at_least": "8%", **SAID, **more})


def made(terms: int = 5, groups: int = 2, n: int = 60) -> pd.DataFrame:
    """Made-up subjects with one row for each of their symptoms."""
    rng = np.random.default_rng(1)
    has = rng.random((n, terms)) < np.linspace(0.6, 0.2, terms)
    who, what = np.nonzero(has)
    return pd.DataFrame(
        {
            "id": who,
            "arm": [f"Group {i % groups + 1}" for i in who],
            "symptom": [f"Symptom {j + 1}" for j in what],
        }
    )


def symptoms(data: pd.DataFrame, **more):
    everybody = pd.DataFrame({"id": range(120)})
    arms = data.drop_duplicates("id")[["id", "arm"]]
    subject_data = everybody.merge(arms, how="inner")
    return ts.plot.radar(
        data,
        "symptom",
        **{"id": "id", "by": "arm", "subject_data": subject_data, **more},
    )


def wrong(plot) -> list[str]:
    """As `faults`, but the names are allowed in the corners around the circle."""
    page = plot._layout_of()
    out = [f for f in faults(page) if not f.endswith("lies in a plot")]
    for i, one in enumerate(page.plots):
        x, y = one.left + one.wide / 2, one.bottom + one.high / 2
        for t in page.texts:
            if t.panel == one.panel.name and t.part == "tick_labels" and t.axis == "x":
                (a, b), (c, d) = t.corners.min(axis=0), t.corners.max(axis=0)
                near = max(a - x, 0, x - c), max(b - y, 0, y - d)
                if np.hypot(*near) < max(rings(plot, i), default=0):
                    out.append(f"{plain(t.line)!r} lies in the circle")
    return out


def corners(plot, group: str, panel: int = 0, part: str = "points") -> np.ndarray:
    """The corners of a group in points, from the center of its plot."""
    one = plot._layout_of().plots[panel]
    (mark,) = [m for m in one.marks if m.part == part and m.group == group]
    return np.stack([mark.x - one.wide / 2, mark.y - one.high / 2], axis=1)


def rings(plot, panel: int = 0) -> list[float]:
    """The radius of each ring in points."""
    one = plot._layout_of().plots[panel]
    middle = one.wide / 2, one.high / 2
    out = []
    for m in one.marks:
        if m.part == "grid":
            far = np.hypot(m.x - middle[0], m.y - middle[1])
            assert np.ptp(far) < 1e-6
            out.append(float(far[0]))
    return out


# ---- numbers


def test_percents_are_the_ones_of_bars_and_of_a_count_by_hand() -> None:
    mine = draw().numbers
    bars = ts.plot.bars(EVENTS, "term", at_least="8%", **SAID).numbers
    both = ["name", "group"]
    for word in ("n", "N", "percent"):
        same = mine.set_index(both)[word].sort_index()
        assert same.tolist() == bars.set_index(both)[word].sort_index().tolist()
    for one in mine.itertuples():
        who = PEOPLE[PEOPLE["group"] == one.group]["id"]
        own = EVENTS[(EVENTS["term"] == one.name) & EVENTS["id"].isin(who)]
        assert (one.n, one.N) == (own["id"].nunique(), len(who))
        assert one.percent == pytest.approx(100 * one.n / one.N)


def test_a_corner_is_as_far_out_as_its_percent() -> None:
    plot = draw().y_axis(limits=(0, 50), ticks=[25, 50])
    rows = plot.numbers
    half, whole = rings(plot)
    assert half == pytest.approx(whole / 2)
    for arm in ARMS:
        own = rows[rows["group"] == arm]["percent"].to_numpy()
        turn = 2 * np.pi * np.arange(len(own)) / len(own)
        want = (own / 50 * whole)[:, None] * np.stack([np.sin(turn), np.cos(turn)], 1)
        assert corners(plot, arm) == pytest.approx(want)
        line = corners(plot, arm, part="lines")
        assert line[:-1] == pytest.approx(want)
        assert line[-1] == pytest.approx(want[0])  # the line is closed
    assert wrong(plot) == []


def test_a_rare_event_in_one_panel_keeps_its_percent() -> None:
    """``at_least=`` chooses the spokes of the figure, not those of one panel."""
    plot = draw(panels="sex", at_least="15%")
    rare = 0
    for row in plot.numbers.itertuples():
        who = PEOPLE[(PEOPLE["group"] == row.group) & (PEOPLE["sex"] == row.panel)]
        own = EVENTS[EVENTS["id"].isin(who["id"]) & (EVENTS["term"] == row.name)]
        assert (row.n, row.N) == (own["id"].nunique(), len(who))
        rare += 0 < row.percent < 15
    assert rare
    page = plot._layout_of()
    assert len(page.plots) == 2
    assert rings(plot, 0) == pytest.approx(rings(plot, 1))
    assert wrong(plot) == []


def test_nobody_at_risk_has_no_corner() -> None:
    people = pd.DataFrame({"id": range(8), "sex": ["F"] * 4 + ["M"] * 4})
    events = pd.DataFrame({"id": [0, 1, 4, 5], "term": ["a", "b", "c", "a"]})
    plot = ts.plot.radar(
        events,
        "term",
        id="id",
        by="sex",
        subject_data=people,
        at_risk={"b": {"sex": "F"}},
    )
    rows = plot.numbers.set_index(["name", "group"])
    assert rows.loc[("b", "M"), "N"] == 0
    assert np.isnan(rows.loc[("b", "M"), "percent"])
    assert len(corners(plot, "F")) == 3
    assert len(corners(plot, "M")) == 2
    (one,) = plot._layout_of().plots
    assert [m.group for m in one.marks if m.part == "bands"] == ["F"]
    assert plot._bytes("svg")
    assert wrong(plot) == []


def test_the_names_of_the_groups_have_their_numbers_of_subjects() -> None:
    size = PEOPLE["group"].value_counts()
    assert texts(draw()._layout_of(), "legend") == [
        f"{a} (N = {size[a]})" for a in ARMS
    ]


def test_a_figure_without_groups() -> None:
    plot = ts.plot.radar(EVENTS, "term", id="id", subject_data=PEOPLE, at_least="8%")
    assert set(plot.numbers["group"]) == {"All"}
    assert texts(plot._layout_of(), "legend") == []
    assert wrong(plot) == []


def test_a_joined_group_and_total_add_a_line() -> None:
    levels = {"group": and_joined(ARMS, "Any dose", ARMS[1:])}
    plot = draw(levels=levels, total="All subjects", at_least="15%")
    rows = plot.numbers.drop_duplicates("group").set_index("group")["N"]
    size = PEOPLE["group"].value_counts()
    assert rows["Any dose"] == size[ARMS[1]] + size[ARMS[2]]
    assert rows["All subjects"] == len(PEOPLE)


def test_polars_gives_the_same_figure() -> None:
    more = {**SAID, "subject_data": pl.from_pandas(PEOPLE), "at_least": "8%"}
    plot = ts.plot.radar(pl.from_pandas(EVENTS), "term", **more)
    assert isinstance(plot.numbers, pl.DataFrame)
    assert plot.numbers["percent"].to_list() == draw().numbers["percent"].tolist()


# ---- parts


def test_the_rings_are_the_y_axis() -> None:
    plot = draw().y_axis(limits=(0, 60), ticks=[30, 60])
    assert {"30%", "60%"} <= set(texts(plot._layout_of()))
    assert len(rings(plot)) == 2
    assert not {"30%", "60%"} & set(
        texts(plot.tick_labels(axis="y", visible=False)._layout_of())
    )
    assert not {"30%", "60%"} & set(texts(plot.y_axis(visible=False)._layout_of()))
    assert rings(plot.grid(visible=False)) == []


@pytest.mark.parametrize("panels", [None, "sex"])
def test_the_notes_speak_of_spokes(panels: str | None) -> None:
    notes = " ".join(draw(at_least="15%", panels=panels).notes)
    assert "once on each spoke and can be on more than one spoke" in notes
    where = "in any group of any panel" if panels else "in any group"
    assert f"pokes with at least 15% {where} are shown" in notes
    assert "row" not in notes


def test_rings_and_spokes_have_a_look_of_their_own() -> None:
    svg = draw(at_least="15%").grid(axis="y", color="#ff0000")._bytes("svg").decode()
    assert svg.count("stroke: #ff0000") == 4
    svg = draw(at_least="15%").grid(axis="x", color="#ff0000")._bytes("svg").decode()
    assert svg.count("stroke: #ff0000") == 4


def test_areas_can_be_hidden() -> None:
    def areas(plot) -> int:
        return sum(m.part == "bands" for m in plot._layout_of().plots[0].marks)

    assert areas(draw()) == 3
    assert areas(draw().bands(visible=False)) == 0
    assert areas(draw().bands(group="Placebo", visible=False)) == 2


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda p: p.y_axis(limits=(0, 5)), "Write a higher limit"),
        (lambda p: p.y_axis(limits=(10, 60)), "the center of a radar plot is 0"),
        (lambda p: p.y_axis(scale="log"), "scale=: not for a radar plot"),
        (lambda p: p.y_axis(label="Subjects"), "label=: not for a radar plot"),
        (lambda p: p.y_axis(minor_ticks=2), "minor_ticks=: not for a radar plot"),
        (lambda p: p.y_axis(reverse=True), "reverse=: not for a radar plot"),
        (lambda p: p.x_axis(label="Event"), "radar plot"),
        (lambda p: p.add_refline(y=20), "radar plot"),
        (lambda p: p.axis_labels(visible=True), "axis_labels\\(\\): not for a radar"),
        (lambda p: p.axis_lines(visible=True), "axis_lines\\(\\): not for a radar"),
        (lambda p: p.minor_grid(), "minor_grid\\(\\): not for a radar"),
        (lambda p: p.data_labels(), "data_labels\\(\\): not for a radar"),
    ],
)
def test_what_has_no_meaning_says_what_to_write(change, said: str) -> None:
    with pytest.raises(InputError, match=said):
        change(draw())._layout_of()


@pytest.mark.parametrize(
    ("more", "said"),
    [
        ({"at_least": "0.1%"}, "names have no room around the plot"),
        ({"at_least": "50%"}, "at least 3"),
        ({"where": {"term": "PRURITUS"}}, "has 1 value to show"),
    ],
)
def test_errors_say_what_to_write(more, said: str) -> None:
    with pytest.raises(InputError, match=said):
        draw(**more)._layout_of()


@pytest.mark.parametrize("name", ["radar", "bars"])
def test_help_for_100_percent_of_a_column_works(name: str) -> None:
    one = getattr(ts.plot, name)
    said = {**SAID, "at_least": "20%", "denominator_by": "sex"}
    with pytest.raises(InputError, match="100% is not clear") as error:
        one(EVENTS, "term", **said)
    assert "within" not in str(error.value) and "columns" not in str(error.value)
    assert "panels='sex'" in str(error.value)
    plot = one(EVENTS, "term", **said, panels="sex")
    size = PEOPLE.groupby(["sex", "group"]).size()
    for (sex, arm), rows in plot.numbers.groupby(["panel", "group"]):
        assert set(rows["N"]) == {size[sex, arm]}


# ---- unusual data


@pytest.mark.parametrize("groups", [1, 2, 6, 12])
def test_any_number_of_groups(groups: int) -> None:
    plot = symptoms(made(groups=groups, n=120))
    assert plot.numbers["group"].nunique() == groups
    assert wrong(plot) == []


@pytest.mark.parametrize("terms", [3, 4, 5, 6, 8, 11, 16])
def test_any_number_of_spokes(terms: int) -> None:
    plot = symptoms(made(terms))
    assert len(corners(plot, "Group 1")) == terms
    assert wrong(plot) == []


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p,
        lambda p: p.layout(width=3.5),
        lambda p: p.layout(width=9),
        lambda p: p.layout(height=3),
        lambda p: p.layout(height=8),
        lambda p: p.font(fontsize=5),
        lambda p: p.font(fontsize=12),
        lambda p: p.tick_labels(axis="x", fontsize=6),
        lambda p: p.tick_labels(axis="x", fontsize=11),
        lambda p: p.legend("bottom"),
        lambda p: p.legend("right"),
        lambda p: p.title("Symptoms").add_footnote("A note."),
    ],
)
def test_no_text_is_cut_or_covered(change) -> None:
    assert wrong(change(draw(at_least="15%"))) == []


def test_very_long_names() -> None:
    data = made().replace({"Symptom 2": LONG, "Group 2": LONG})
    plot = symptoms(data)
    assert wrong(plot) == []
    assert LONG in " ".join(texts(plot._layout_of(), "tick_labels"))


def test_equal_percents_and_a_single_subject() -> None:
    one = pd.DataFrame({"id": [1, 1, 1], "term": ["a", "b", "c"]})
    plot = ts.plot.radar(one, "term", id="id", subject_data=pd.DataFrame({"id": [1]}))
    assert plot.numbers["percent"].tolist() == [100.0] * 3
    assert np.hypot(*corners(plot, "All").T) == pytest.approx([rings(plot)[-1]] * 3)
    assert wrong(plot) == []


def test_an_event_that_nobody_had_is_in_the_center() -> None:
    names = {"symptom": ["Symptom 1", "Symptom 2", "Symptom 3", "Dizziness"]}
    plot = symptoms(made(), by=None, levels=names)
    assert plot.numbers["percent"].iloc[-1] == 0
    assert corners(plot, "All")[-1] == pytest.approx((0, 0))
