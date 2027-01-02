"""Combinations of many sets: every bar and every dot against pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import upset
from tabsummary.plot._measure import plain

RNG = np.random.default_rng(8)
KINDS = ["Pain", "Rash", "Cough", "Fever", "Fall"]
EFFECTS = pd.DataFrame(
    {
        "id": RNG.integers(0, 90, 220),
        "what": RNG.choice(KINDS, 220, p=[0.4, 0.25, 0.15, 0.15, 0.05]),
    }
)
PEOPLE = pd.DataFrame({"id": range(100), "arm": RNG.choice(["Drug", "Placebo"], 100)})
COMBINED = EFFECTS.groupby("id")["what"].agg(lambda v: frozenset(v))


def draw(sets: Any = "what", data: Any = EFFECTS, **more: Any) -> Any:
    return upset(data, sets, **{"id": "id", "subject_data": PEOPLE, **more})


def columns(plot: Any) -> list[tuple[frozenset[str], float, int]]:
    """Each column as a reader finds it: the names at its dark dots, the height of its
    bar and the number above it."""
    page = plot._layout_of()
    names = [t for t in page.texts if t.part == "tick_labels"]
    numbers = [t for t in page.texts if t.part == "data_labels"]
    (dots,) = [m for m in page.marks if m.part == "points" and "tint" not in m.own]
    bars = [m for m in page.marks if m.part == "bars" and m.x.min() > names[0].x]
    out = []
    for x in dict.fromkeys(dots.x):
        inside = frozenset(
            plain(min(names, key=lambda t: abs(t.corners[:, 1].mean() - y)).line)
            for y in dots.y[dots.x == x]
        )
        own = [m for m in bars if m.x.min() < x < m.x.max()]
        (number,) = [
            t for t in numbers
            if t.x > names[0].x and abs(t.corners[:, 0].mean() - x) < 3
        ]  # fmt: skip
        high = max(m.y.max() for m in own) - min(m.y.min() for m in own)
        assert number.y > max(m.y.max() for m in own)
        out.append((inside, high, int(plain(number.line))))
    return out


def seen(plot: Any) -> dict[frozenset[str], int]:
    """The columns. Each number says what its bar shows."""
    found = columns(plot)
    one = found[0][1] / found[0][2]
    assert [high / one for _, high, _ in found] == pytest.approx(
        [n for _, _, n in found]
    )
    return {names: n for names, _, n in found}


def test_each_bar_is_as_high_as_its_combination() -> None:
    plot = draw(top=60)
    assert seen(plot) == dict(COMBINED.value_counts())
    numbers = [*seen(plot).values()]
    assert numbers == sorted(numbers, reverse=True)
    nobody = 100 - len(COMBINED)
    assert f"{nobody} subjects are in none of these sets." in plot.notes
    found = plot.results.query("statistic == 'n'")
    assert found["value"].tolist() == plot.numbers["subjects"].tolist()


def test_the_sets_stand_in_the_order_of_their_size() -> None:
    page = draw()._layout_of()
    want = EFFECTS.groupby("what")["id"].nunique().sort_values(ascending=False)
    assert texts(page, "tick_labels") == list(want.index)
    left = min(t.x for t in page.texts if t.part == "tick_labels")
    bars = [m for m in page.marks if m.part == "bars" and m.x.max() < left]
    one = np.ptp(bars[0].x) / want.iloc[0]
    assert [np.ptp(m.x) / one for m in bars] == pytest.approx(list(want))
    beside = [t for t in page.texts if t.part == "data_labels" and t.x < left]
    assert [int(plain(t.line)) for t in beside] == list(want)
    own = draw(levels={"what": KINDS})
    assert texts(own._layout_of(), "tick_labels") == KINDS


def test_most_limits_the_bars_and_counts_the_rest() -> None:
    plot = draw(top=4)
    want = COMBINED.value_counts()
    assert sorted(seen(plot).values(), reverse=True) == list(want[:4])
    rest = (
        f"Not shown: {len(want) - 4} more combinations with {want[4:].sum()} subjects."
    )
    assert rest in plot.notes


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_groups_divide_the_bars(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    plot = draw(data=turn(EFFECTS), subject_data=turn(PEOPLE), by="arm", top=60)
    assert seen(plot) == dict(COMBINED.value_counts())
    rows = plot.numbers if engine == "pandas" else plot.numbers.to_pandas()
    arm = PEOPLE.set_index("id")["arm"]
    drug = COMBINED[arm.loc[COMBINED.index].to_numpy() == "Drug"]
    own = rows[(rows["group"] == "Drug") & (rows["part"] == "combination")]
    first = own[own["sets"] == "Only Pain"]["subjects"].item()
    assert first == (drug == frozenset({"Pain"})).sum()
    assert own["subjects"].sum() == len(drug)
    page = plot._layout_of()
    n = int((PEOPLE["arm"] == "Drug").sum())
    assert f"Drug (N = {n})" in texts(page, "legend")
    # The first group stands on the axis, the next one on top of it.
    low, high = [m for m in page.marks if m.part == "bars"][:2]
    assert (low.group, high.group) == ("Drug", "Placebo")
    assert low.y.max() == pytest.approx(high.y.min())
    assert low.own["color"] != high.own["color"]
    subjects = ts.subject_data(turn(PEOPLE), id="id", by="arm")
    assert subjects.plot.upset(turn(EFFECTS), "what", top=60).alt == plot.alt


def test_a_hidden_group_leaves_its_part_of_the_numbers() -> None:
    plot = draw(by="arm", top=60).group("Placebo", visible=False)
    arm = PEOPLE.set_index("id")["arm"]
    drug = COMBINED[arm.loc[COMBINED.index].to_numpy() == "Drug"]
    page = plot._layout_of()
    left = min(t.x for t in page.texts if t.part == "tick_labels")
    numbers = [t for t in page.texts if t.part == "data_labels" and t.x > left]
    assert sum(int(plain(t.line)) for t in numbers) == len(drug)
    assert not [m for m in page.marks if m.group == "Placebo"]


def test_columns_with_yes_and_no() -> None:
    data = pd.DataFrame({k: RNG.random(60) > 0.5 for k in "abcd"})
    plot = upset(data, list("abcd"), one_row_per_subject=True)
    want = data[data.any(axis=1)].value_counts()
    got = {tuple(k in names for k in "abcd"): n for names, n in seen(plot).items()}
    assert got == {tuple(map(bool, k)): n for k, n in want.items()}


def test_an_empty_cell_counts_as_no_and_a_note_says_so() -> None:
    data = pd.DataFrame({"a": ["yes", None, "yes"], "b": ["no", "yes", "yes"]})
    plot = upset(data, ["a", "b"], one_row_per_subject=True)
    assert "a: missing in 1 subject, counted as no." in plot.notes


def test_the_dots_and_lines_show_what_belongs_together() -> None:
    page = draw()._layout_of()
    lines = [m for m in page.marks if m.part == "lines"]
    light, dark = [m for m in page.marks if m.part == "points"]
    assert light.own["tint"] and len(light.x) + len(dark.x) == 5 * len(lines)
    for m in lines:
        own = dark.y[dark.x == m.x[0]]
        assert {*m.y} == {own.min(), own.max()}


def test_the_methods_change_what_they_name() -> None:
    plot = draw(by="arm").group("Drug", color="#123456").points(color="red")
    svg = plot._bytes("svg").decode()
    assert "#123456" in svg and "#ff0000" in svg
    page = (
        draw().replace_text({"Pain": "Ache", "Subjects in the set": "All"})._layout_of()
    )
    assert {"Ache", "All"} <= set(texts(page))
    plain_ = draw().stripes(visible=False).axis_labels(visible=False)._layout_of()
    assert not [m for m in plain_.marks if m.part == "stripes"]
    assert not texts(plain_, "axis_labels") and not faults(plain_)
    assert len(draw(by="arm").legend("right")._layout_of().keys) == 2


@pytest.mark.parametrize("sets", [2, 5, 14, 40])
def test_long_names_and_many_sets_can_be_read(sets: int) -> None:
    names = [
        f"{i} disorders of the skin and of the tissue below the skin"
        for i in range(sets)
    ]
    data = pd.DataFrame(
        {"id": RNG.integers(0, 400, 1200), "what": RNG.choice(names, 1200)}
    )
    people = pd.DataFrame({"id": range(400)})
    people["arm"] = [f"Group {i % 12} of this study" for i in range(400)]
    many = draw(data=data, subject_data=people, by="arm")
    one = draw(data=data, subject_data=None, top=1)
    for plot in (many, one, many.font(fontsize=5), one.font(fontsize=12)):
        page = plot._layout_of()
        assert not faults(page)
        assert "".join(texts(page, "tick_labels")).count("below the") == sets


def test_large_numbers_are_turned_where_they_have_no_room() -> None:
    data = pd.DataFrame({k: RNG.random(90_000) > 0.4 for k in "abcd"})
    plot = upset(data, list("abcd"), one_row_per_subject=True)
    wide, small = plot._layout_of(), plot.layout(width=3.0)._layout_of()
    assert {t.rotation for t in wide.texts} == {0.0}
    assert {t.rotation for t in small.texts} == {0.0, 90.0}
    assert not faults(wide) and not faults(small)


def test_nobody_in_any_set() -> None:
    data = pd.DataFrame({"a": [False, False], "b": [False, False]})
    plot = upset(data, ["a", "b"], one_row_per_subject=True)
    assert texts(plot._layout_of(), "data_labels") == ["No values"]
    assert "2 subjects are in none of these sets." in plot.notes


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"sets": None}, "say what the sets are"),
        ({"sets": {"One": {"what": "Pain"}}}, "1 set cannot overlap"),
        ({"sets": ["what", "id"]}, "needs variables with yes and no"),
        ({"top": 0}, "from 1 to 60"),
        ({"top": True}, "from 1 to 60"),
        ({"sets": "wat"}, "Did you mean 'what'"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_what_does_not_fit_the_figure_stops_with_help() -> None:
    many = pd.DataFrame({"id": 1, "what": [f"w{i}" for i in range(50)]})
    with pytest.raises(InputError, match="50 sets are too many"):
        upset(many, "what", id="id")
    with pytest.raises(InputError, match="never overlap"):
        upset(PEOPLE, "arm", one_row_per_subject=True)
    with pytest.raises(InputError, match="Did you mean 'Drug'"):
        draw(by="arm").group("Drg", color="red")
    with pytest.raises(InputError, match=r"top= shows fewer.*width="):
        draw().layout(width=1.5)._layout_of()
    with pytest.raises(InputError, match="height="):
        draw().layout(height=1.2)._layout_of()
    with pytest.raises(InputError, match="Did you mean 'Subjects in the set'"):
        draw().replace_text({"Subjects in a set": "Patients"})._layout_of()
    with pytest.raises(InputError, match="has no axes"):
        draw().legend("lines")
    with pytest.raises(InputError, match="no axes"):
        draw().y_axis(label="n")
