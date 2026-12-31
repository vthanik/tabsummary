"""Combinations of many sets: every bar and every dot against pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot.upset import upset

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
    return upset(data, sets, **{"id": "id", "out_of": PEOPLE, **more})


def seen(plot: Any) -> dict[frozenset[str], int]:
    """Each column as a reader finds it: names at the dots, height of the bar."""
    top, _, dots = plot.axes
    names = {round(t.xy[1]): t.get_text() for t in dots.texts if t.get_text().strip()}
    out: dict[frozenset[str], int] = {}
    for line in dots.lines:
        if line.get_marker() != "o" or line.get_color() != "#1A1A1A":
            continue
        x = line.get_xdata()[0]
        inside = frozenset(names[round(y)] for y in line.get_ydata())
        bars = [p for p in top.patches if abs(p.get_x() + p.get_width() / 2 - x) < 0.01]
        out[inside] = round(sum(p.get_height() for p in bars))
    return out


def test_each_bar_is_as_high_as_its_combination() -> None:
    plot = draw(most=60)
    want = COMBINED.value_counts()
    assert seen(plot) == dict(want)
    heights = [p.get_height() for p in plot.axes[0].patches]
    assert heights == sorted(heights, reverse=True)
    nobody = 100 - len(COMBINED)
    assert f"{nobody} subjects are in none of these sets." in plot.notes


def test_the_sets_stand_in_the_order_of_their_size() -> None:
    plot = draw()
    side = plot.axes[1]
    want = EFFECTS.groupby("what")["id"].nunique().sort_values(ascending=False)
    bars = sorted(side.patches, key=lambda p: -p.get_y())
    assert [p.get_width() for p in bars] == list(want)
    numbers = [int(t.get_text()) for t in side.texts if t.get_text().isdigit()]
    assert numbers == list(want)
    names = [t.get_text() for t in plot.axes[2].texts if t.get_text()]
    assert names == list(want.index)
    own = draw(levels={"what": KINDS})
    assert [t.get_text() for t in own.axes[2].texts if t.get_text()] == KINDS


def test_most_limits_the_bars_and_counts_the_rest() -> None:
    plot = draw(most=4)
    want = COMBINED.value_counts()
    assert sorted(seen(plot).values(), reverse=True) == list(want[:4])
    rest = (
        f"Not shown: {len(want) - 4} more combinations with {want[4:].sum()} subjects."
    )
    assert any(n.startswith(rest) for n in plot.notes)


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_groups_divide_the_bars(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    plot = draw(data=turn(EFFECTS), out_of=turn(PEOPLE), by="arm", most=60)
    assert seen(plot) == dict(COMBINED.value_counts())
    rows = plot.frame if engine == "pandas" else plot.frame.to_pandas()
    arm = PEOPLE.set_index("id")["arm"]
    drug = COMBINED[arm.loc[COMBINED.index].to_numpy() == "Drug"]
    own = rows[(rows["group"] == "Drug") & (rows["part"] == "combination")]
    first = own[own["sets"] == "Only Pain"]["subjects"].item()
    assert first == (drug == frozenset({"Pain"})).sum()
    assert own["subjects"].sum() == len(drug)
    n = int((PEOPLE["arm"] == "Drug").sum())
    assert f"Drug (N = {n})" in words(plot.figure)
    # The first group stands on the axis, the next one on top of it.
    low, high = (
        plot.axes[0].patches[0],
        plot.axes[0].patches[len(own[own.subjects > 0])],
    )
    assert low.get_y() == 0 and high.get_y() > 0
    assert low.get_facecolor() != high.get_facecolor()
    subjects = ts.subject_data(turn(PEOPLE), id="id", by="arm")
    assert subjects.plot.upset(turn(EFFECTS), "what", most=60).alt == plot.alt


def test_columns_with_yes_and_no() -> None:
    data = pd.DataFrame({k: RNG.random(60) > 0.5 for k in "abcd"})
    plot = upset(data, list("abcd"))
    want = data[data.any(axis=1)].value_counts()
    got = {tuple(k in names for k in "abcd"): n for names, n in seen(plot).items()}
    assert got == {tuple(map(bool, k)): n for k, n in want.items()}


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
    people["arm"] = [f"Group {i % 5} of this study" for i in range(400)]
    check_readable(draw(data=data, out_of=people, by="arm"))
    check_readable(draw(data=data, out_of=None, most=1))


def test_nobody_in_any_set() -> None:
    data = pd.DataFrame({"a": [False, False], "b": [False, False]})
    plot = upset(data, ["a", "b"])
    check_readable(plot)
    assert "2 subjects are in none of these sets." in plot.notes


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"sets": None}, "say what the sets are"),
        ({"most": 0}, "from 1 to 60"),
        ({"colors": {"Pain": "red"}}, "only with by="),
        ({"by": "arm", "colors": {"Drg": "red"}}, "Did you mean 'Drug'"),
        ({"size": (3, 4)}, "too narrow for 1"),
        ({"x_axis": {}}, "has no meaning"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)
    many = pd.DataFrame({"id": 1, "what": [f"w{i}" for i in range(50)]})
    with pytest.raises(InputError, match="50 sets are too many"):
        upset(many, "what", id="id")


def test_a_bar_above_the_axis_is_cut_and_counted() -> None:
    a, b = [True] * 47 + [False] * 6, [False] * 40 + [True] * 13
    data = pd.DataFrame({"a": a, "b": b})
    whole = upset(data, ["a", "b"])
    assert not [n for n in whole.notes if "beyond" in n]
    for high in (30, 5):
        plot = upset(data, ["a", "b"], y_axis={"max": high})
        top = plot.axes[0]
        over = sum(n > high for n in (40, 7, 6))
        says = "1 bar extends" if over == 1 else f"{over} bars extend"
        assert f"{says} beyond the axis range." in plot.notes
        texts = {t.get_text(): t.xy[1] for t in top.texts}
        assert texts["40"] == high and texts["6"] == min(6, high)
        assert plot.numbers["subjects"].max() == 47
        check_readable(plot)
