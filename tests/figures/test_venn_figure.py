"""Circles of two or three sets: every number against a count in pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import venn
from tabsummary.plot._measure import plain

RNG = np.random.default_rng(5)
KINDS = ["Rash", "Cough", "Pain"]
EFFECTS = pd.DataFrame({"id": RNG.integers(0, 80, 160), "what": RNG.choice(KINDS, 160)})
PEOPLE = pd.DataFrame({"id": range(100), "arm": RNG.choice(["Drug", "Placebo"], 100)})
LONG = {
    "General disorders and administration site conditions": {"what": "Rash"},
    "Skin and subcutaneous tissue disorders": {"what": "Cough"},
    "Another set with quite a long name that goes on": {"what": "Pain"},
}


def draw(sets: Any = "what", data: Any = EFFECTS, **more: Any) -> Any:
    return venn(data, sets, **{"id": "id", "levels": {"what": KINDS}, **more})


def ids(what: str) -> set[int]:
    return set(EFFECTS.loc[EFFECTS["what"] == what, "id"])


def circles(page: Any, panel: str = "") -> dict[str, tuple[Any, float]]:
    """The middle and the radius of the outline of each set."""
    return {
        m.group: (
            np.array([np.ptp(m.x) / 2 + m.x.min(), np.ptp(m.y) / 2 + m.y.min()]),
            np.ptp(m.x) / 2,
        )
        for m in page.marks
        if m.shape == "line" and m.panel == panel
    }


def regions(page: Any, panel: str = "") -> dict[frozenset[str], int]:
    """The number in each area as a reader finds it. All its corners are in there."""
    around, out = circles(page, panel), {}
    for text in page.texts:
        if text.panel != panel or not plain(text.line).isdigit():
            continue
        inside = []
        for name, (middle, radius) in around.items():
            away = np.hypot(*(text.corners - middle).T) < radius
            assert away.all() or not away.any(), f"{plain(text.line)} on a line"
            if away.all():
                inside.append(name)
        assert inside and frozenset(inside) not in out
        out[frozenset(inside)] = int(plain(text.line))
    return out


def counted(kinds: list[str], who: set[int]) -> dict[frozenset[str], int]:
    """For each area: who has exactly these."""
    out: dict[frozenset[str], int] = {}
    for one in who:
        own = frozenset(k for k in kinds if one in ids(k))
        out[own] = out.get(own, 0) + 1
    return out


@pytest.mark.parametrize("many", [2, 3])
def test_each_number_stands_where_it_belongs(many: int) -> None:
    kinds = KINDS[:many]
    plot = draw(subject_data=PEOPLE, levels={"what": kinds})
    page, everybody = plot._layout_of(), {*PEOPLE["id"]}
    want = counted(kinds, everybody)
    nobody = want.pop(frozenset())
    found = regions(page)
    assert len(found) == 2**many - 1
    assert {k: n for k, n in found.items() if n} == want
    said = texts(page)
    assert f"None of them: {nobody}" in said
    assert [t for t in said if t[:2] == "n "] == [f"n = {len(ids(k))}" for k in kinds]
    assert texts(page, "tick_labels") == kinds
    assert plot.numbers["subjects"].sum() == len(everybody)
    share = plot.results.query("statistic == 'percent'")["value"]
    assert share.sum() == pytest.approx(100)


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_group_has_its_own_circles(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    plot = draw(data=turn(EFFECTS), subject_data=turn(PEOPLE), by="arm")
    rows = plot.numbers if engine == "pandas" else plot.numbers.to_pandas()
    page = plot._layout_of()
    for arm in ("Drug", "Placebo"):
        who = {*PEOPLE.loc[PEOPLE["arm"] == arm, "id"]}
        assert f"{arm} (N = {len(who)})" in texts(page, "panel_labels")
        want = counted(KINDS, who)
        nobody = want.pop(frozenset())
        found = regions(page, arm)
        assert {k: n for k, n in found.items() if n} == want
        own = rows[rows["group"] == arm]
        assert own["subjects"].sum() == len(who) == own["of"].iloc[0]
        assert own.set_index("sets")["subjects"]["None of them"] == nobody
        both = own.set_index("sets").loc["Only Rash and Pain"]
        assert both["percent"] == pytest.approx(100 * both["subjects"] / len(who))
    subjects = ts.subject_data(turn(PEOPLE), id="id", by="arm")
    again = subjects.plot.venn(turn(EFFECTS), "what", levels={"what": KINDS})
    assert again.alt == plot.alt


def test_a_total_has_circles_too() -> None:
    page = draw(subject_data=PEOPLE, by="arm", total="All")._layout_of()
    assert "All (N = 100)" in texts(page, "panel_labels")
    want = counted(KINDS, {*PEOPLE["id"]})
    del want[frozenset()]
    assert {k: n for k, n in regions(page, "All").items() if n} == want


def test_other_ways_to_write_sets() -> None:
    sets = {
        "Rash": {"what": "Rash"},
        "Low number": {"data": PEOPLE, "where": {"id": "<30"}},
    }
    rows = draw(sets, subject_data=PEOPLE).numbers
    rash, low = ids("Rash"), set(range(30))
    both, one, two, none = rows["subjects"]
    assert (both, one, two) == (len(rash & low), len(rash - low), len(low - rash))
    assert none == 100 - len(rash | low)
    flags = pd.DataFrame(
        {"smoker": ["Y", "N", "Y", None], "Diabetes": [True, True, False, False]}
    )
    plot = venn(
        flags,
        ["smoker", "Diabetes"],
        one_row_per_subject=True,
        labels={"smoker": "Smoker"},
    )
    assert plot.numbers["subjects"].tolist() == [1, 1, 1, 1]
    assert plot.numbers["sets"][1] == "Only Smoker"
    assert "Smoker: missing in 1 subject, counted as no." in plot.notes


def test_rows_that_belong_to_no_set_are_counted() -> None:
    data = pd.DataFrame({"id": [1, 1, 2, 3], "what": ["Rash", "Cough", "Pain", None]})
    plot = draw(data=data, levels={"what": ["Rash", "Cough"]})
    assert plot.numbers["subjects"].tolist() == [1, 0, 0, 2]
    assert "Not in any set: 1 subject with missing what." in plot.notes
    assert "Not in any set: 1 subject with another value of what." in plot.notes


@pytest.mark.parametrize("groups", [1, 2, 3, 4, 5, 8, 12])
def test_long_names_and_many_groups_can_be_read(groups: int) -> None:
    data = PEOPLE.assign(arm=[f"Group {i % groups} of the study" for i in range(100)])
    by = "arm" if groups > 1 else None
    for many in (2, 3):
        sets = dict([*LONG.items()][:many])
        plot = draw(sets, subject_data=data, by=by)
        for size in (5, 9, 12):
            page = plot.font(fontsize=size)._layout_of()
            assert not faults(page)
            for panel in data["arm"].unique() if by else [""]:
                assert len(regions(page, panel)) == 2**many - 1
            assert " ".join(texts(page, "tick_labels")).count("General") == groups
    assert not faults(
        draw(LONG, subject_data=data, by=by).layout(width=3.5)._layout_of()
    )


def test_circles_grow_for_large_numbers() -> None:
    data = pd.DataFrame({k: RNG.random(120_000) > 0.5 for k in "abc"})
    for size in (8, 12):
        plot = (
            venn(data, list("abc"), one_row_per_subject=True)
            .layout(width=3)
            .font(fontsize=size)
        )
        found = regions(plot._layout_of())
        assert len(found) == 7 and min(found.values()) > 10_000
    large = venn(data, list("abc"), one_row_per_subject=True).data_labels(fontsize=20)
    assert len(regions(large._layout_of())) == 7


def test_a_name_stands_over_its_circle() -> None:
    page = draw(subject_data=PEOPLE)._layout_of()
    around = circles(page)
    at = {plain(t.line): t.corners.mean(axis=0) for t in page.texts}
    for name, up in (("Rash", 1), ("Cough", 1), ("Pain", -1)):
        middle, radius = around[name]
        assert abs(at[name][0] - middle[0]) < radius
        assert (at[name][1] - middle[1]) * up > radius


def test_the_methods_change_what_they_name() -> None:
    plot = draw(subject_data=PEOPLE, by="arm").group("Rash", color="#123456")
    assert plot._bytes("svg").decode().count("#123456") >= 4  # area and outline
    light = draw().areas(alpha=0.3)._bytes("svg").decode()
    assert light.count("opacity: 0.3") == 3  # the outlines stay solid
    page = (
        draw()
        .replace_text({"Rash": "Red skin", "None of them": "Neither"})
        ._layout_of()
    )
    assert "Red skin" in texts(page) and any("Neither" in t for t in texts(page))
    page = draw(subject_data=PEOPLE).data_labels(visible=False)._layout_of()
    assert texts(page)[:3] == ["Rash", "Cough", "Pain"] and not faults(page)
    assert not any(c.isdigit() for t in texts(page) for c in t)
    page = draw(subject_data=PEOPLE).tick_labels(visible=False)._layout_of()
    assert not texts(page, "tick_labels") and len(regions(page)) == 7
    assert not draw().areas(visible=False)._layout_of().marks
    page = draw(subject_data=PEOPLE, by="arm").layout(columns=1)._layout_of()
    tops = {t.y for t in page.texts if t.part == "panel_labels"}
    assert len(tops) == 2


def test_nobody_at_all() -> None:
    data = pd.DataFrame({"a": [False, False], "b": [False, False]})
    assert "None of them: 2" in texts(
        venn(data, ["a", "b"], one_row_per_subject=True)._layout_of()
    )
    page = venn(data[:0], ["a", "b"], one_row_per_subject=True)._layout_of()
    assert texts(page, "data_labels") == ["No values"]


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"sets": None}, "say what the sets are"),
        ({"sets": "waht"}, "Did you mean 'what'"),
        ({"sets": {"A": {"what": "Rash"}}}, "1 set cannot overlap"),
        ({"sets": {"A": "Rash", "B": "Pain"}}, "write a condition"),
        ({"sets": ["id", "what"]}, "yes and no"),
        ({"sets": "arm", "data": PEOPLE, "levels": None}, "only one row"),
        ({"sets": {"A": {"data": PEOPLE, "what": 1}, "B": {}}}, 'belong into "where"'),
        ({"levels": {"what": ["Rash"]}}, "nothing can overlap"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_what_does_not_fit_the_figure_stops_with_help() -> None:
    many = pd.DataFrame({"id": [1, 1, 1, 1], "what": list("abcd")})
    with pytest.raises(InputError, match="upset"):
        venn(many, "what", id="id")
    with pytest.raises(InputError, match="Did you mean 'Rash'"):
        draw().group("Rush", color="red")
    with pytest.raises(InputError, match="levels="):
        draw().group("Rash", visible=False)._layout_of()
    with pytest.raises(InputError, match="height="):
        draw().layout(width=7, height=1.5)._layout_of()
    with pytest.raises(InputError, match="width="):
        draw(subject_data=PEOPLE, by="arm").layout(width=2, columns=2)._layout_of()
    with pytest.raises(InputError, match="no axes"):
        draw().y_axis(label="n")
    with pytest.raises(AttributeError, match=r"\.areas\(\)"):
        draw().circles(color="red")


def test_a_number_on_dark_circles_is_white() -> None:
    plot = draw(subject_data=PEOPLE).areas(alpha=0.9).group("Rash", color="navy")
    page = plot._layout_of()
    colors = {
        frozenset(k): t.font.color
        for t in page.texts
        if plain(t.line).isdigit()
        for k in [[n for n, (m, r) in circles(page).items()
                   if np.hypot(*(t.corners.mean(axis=0) - m)) < r]]
    }  # fmt: skip
    assert colors[frozenset(["Rash"])] == "#FFFFFF"
    assert colors[frozenset(["Cough"])] != "#FFFFFF"
