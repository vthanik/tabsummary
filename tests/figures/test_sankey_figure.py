"""Categories from visit to visit: every bar and band against a cross table."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import sankey
from tabsummary.plot._measure import width

RNG = np.random.default_rng(11)
WEEKS = ["Baseline", "Week 4", "Week 12"]
STATES = ["Low", "Normal", "High"]
WIDE = pd.DataFrame(
    {"id": range(120), "arm": RNG.choice(["Drug", "Placebo"], 120)}
    | {w: RNG.choice(STATES, 120, p=[0.2, 0.6, 0.2]) for w in WEEKS}
)
WIDE.loc[RNG.choice(120, 25, replace=False), "Week 12"] = None
WIDE.loc[[3, 70], "Week 4"] = None
LONG = WIDE.melt(["id"], WEEKS, "week", "state").dropna()
PEOPLE = WIDE[["id", "arm"]]
LEVELS = {"week": WEEKS, "state": STATES}


def draw(value: Any = "state", data: Any = LONG, **more: Any) -> Any:
    words = {"id": "id", "subject_data": PEOPLE, "x": "week", "levels": LEVELS, **more}
    return sankey(data, value, **words)


def table(a: str, b: str, data: pd.DataFrame = WIDE) -> dict[tuple[str, str], int]:
    found = data.fillna("Missing").groupby([a, b]).size()
    return {k: int(v) for k, v in found.items()}


def shapes(plot: Any, part: str) -> list[Any]:
    return [m for m in plot._layout_of().marks if m.part == part]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_bars_and_bands_are_as_high_as_the_counts(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    plot = draw(data=turn(LONG), subject_data=turn(PEOPLE))
    bars, bands = shapes(plot, "bars"), shapes(plot, "bands")
    places = sorted({round(m.x.min(), 3) for m in bars})
    assert len(places) == 3
    one = sum(np.ptp(m.y) for m in bars) / 360  # the height of one subject
    where: dict[tuple[int, str], Any] = {}
    for i, (week, x) in enumerate(zip(WEEKS, places, strict=True)):
        own = [m for m in bars if round(m.x.min(), 3) == x]
        own.sort(key=lambda m: -m.y.max())
        want = WIDE[week].fillna("Missing").value_counts()
        assert [m.group for m in own] == [n for n in [*STATES, "Missing"] if n in want]
        assert [round(np.ptp(m.y) / one, 6) for m in own] == [
            want[m.group] for m in own
        ]
        where |= {(i, m.group): m for m in own}

    def touched(i: int, low: float, high: float) -> str:
        """The bar at which this end of a band stands."""
        (found,) = [
            n for (at, n), m in where.items()
            if at == i and m.y.min() - 1e-6 <= low and high <= m.y.max() + 1e-6
        ]  # fmt: skip
        return found

    seen: list[dict[tuple[str, str], int]] = [{}, {}]
    ends_at: dict[tuple[int, str, str], list[tuple[float, float]]] = {}
    for m in bands:
        half = len(m.x) // 2
        (x0, x1), (y0, y1) = m.x[[0, half - 1]], m.y[[0, half - 1]]
        i = 0 if x0 < places[1] else 1
        assert x1 == pytest.approx(places[i + 1], abs=0.01)
        high = y0 - m.y[-1]
        assert high == pytest.approx(y1 - m.y[half])
        ends = touched(i, y0 - high, y0), touched(i + 1, y1 - high, y1)
        assert ends[0] == m.group  # the color of where they come from
        ends_at.setdefault((i, ends[0], "out"), []).append((y0 - high, y0))
        ends_at.setdefault((i + 1, ends[1], "in"), []).append((y1 - high, y1))
        seen[i][ends] = round(high / one)
    assert seen == [table("Baseline", "Week 4"), table("Week 4", "Week 12")]
    # At each bar the bands stand one below the other, from its top to its end.
    for (i, name, _), own in ends_at.items():
        bar = where[i, name]
        edges = [bar.y.min(), *(e for band in sorted(own) for e in band), bar.y.max()]
        assert edges[::2] == pytest.approx(edges[1::2])


def test_the_bands_fill_each_bar() -> None:
    frame = draw().numbers
    bars, bands = frame[frame["part"] == "bar"], frame[frame["part"] == "band"]
    size = dict(bars.set_index(["visit", "from"])["subjects"])
    for sides in (["visit", "from"], ["next_visit", "to"]):
        for place, count in bands.groupby(sides)["subjects"].sum().items():
            assert size[place] == count
    assert set(bars.groupby("visit")["subjects"].sum()) == {120}
    found = draw().results.query("statistic == 'n'")["value"].tolist()
    assert found == frame["subjects"].tolist()


def test_a_list_of_columns_is_the_same_figure() -> None:
    plot = sankey(WIDE, WEEKS, levels={"Baseline": STATES}, id="id")
    assert plot.alt == draw().alt
    # Without levels= severity has its own order.
    data = pd.DataFrame(
        {"a": ["Mild", "Severe", "Mild"], "b": ["Moderate", "Life threatening", None]}
    )
    names = list(
        dict.fromkeys(
            sankey(data, ["a", "b"], one_row_per_subject=True).numbers["from"]
        )
    )
    assert names == ["Mild", "Moderate", "Severe", "Life threatening", "Missing"]


def test_groups_side_by_side() -> None:
    plot = draw(by="arm")
    drug = WIDE[WIDE["arm"] == "Drug"]
    rows = plot.numbers.query("part == 'band' and group == 'Drug' and subjects > 0")
    rows = rows[rows["visit"] == "Baseline"][["from", "to", "subjects"]]
    got = {(a, b): n for a, b, n in rows.itertuples(index=False)}
    assert got == table("Baseline", "Week 4", drug)
    assert f"Drug (N = {len(drug)})" in texts(plot._layout_of(), "panel_labels")
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    again = subjects.plot.sankey(LONG, "state", x="week", levels=LEVELS)
    assert again.alt == plot.alt
    everybody = draw(by="arm", total="All").numbers.query("group == 'All'")
    assert everybody["subjects"].tolist() == draw().numbers["subjects"].tolist()


def test_the_columns_of_the_layout_decide_how_many_plots_stand_side_by_side() -> None:
    plot = draw(by="arm")
    beside, below = plot._layout_of(), plot.layout(columns=1)._layout_of()
    heads = [
        [(t.x + width(t.line, t.font) / 2, t.y) for t in page.texts
         if t.part == "panel_labels"]
        for page in (beside, below)
    ]  # fmt: skip
    (left, high), (right, other) = heads[0]
    assert high == other and right > left + 100
    (left, high), (right, lower) = heads[1]
    assert left == pytest.approx(right) and high > lower + 100
    with pytest.raises(InputError, match="none that can stand so"):
        draw().layout(columns=2)


def test_a_subject_without_a_group_is_told_in_a_note() -> None:
    people = PEOPLE.copy()
    people.loc[0, "arm"] = None
    assert any("1 subject" in n for n in draw(by="arm", subject_data=people).notes)


def test_bands_without_a_number_are_counted() -> None:
    plot = draw()
    page = plot._layout_of()
    thin = len(page.marks) - len(texts(page, "data_labels"))
    assert thin > 0
    assert f"{thin} bands are too thin to be labeled." in plot.notes
    assert not any("too thin" in n for n in plot.data_labels(visible=False).notes)
    # With more height, more of them have room.
    assert not any("too thin" in n for n in plot.layout(height=15).notes)


# ---- names beside the last bars, or a legend


def test_the_names_stand_beside_the_last_bars_if_all_have_room() -> None:
    page = draw().legend("lines")._layout_of()
    names = [t for t in page.texts if t.part == "legend"]
    assert texts(page, "legend") == [*STATES, "Missing"]
    assert not page.keys
    last = max(m.x.max() for m in page.marks)
    assert all(last < t.x < last + 10 for t in names)
    # Nobody is normal at the end, so there is no bar for that name.
    data = pd.DataFrame({"a": ["Low", "Normal", "High"], "b": ["Low", "High", "High"]})
    assert (
        len(
            sankey(data, ["a", "b"], one_row_per_subject=True)
            .legend("lines")
            ._layout_of()
            .keys
        )
        == 3
    )
    assert len(draw(by="arm").legend("lines")._layout_of().keys) == 4


@pytest.mark.parametrize("loc", ["top", "bottom", "left", "right"])
def test_the_legend_has_its_own_space(loc: Any) -> None:
    page = draw().legend(loc, border=True)._layout_of()
    assert len(page.keys) == 4
    x = np.concatenate([m.x for m in page.marks])
    y = np.concatenate([m.y for m in page.marks])
    (box,) = [b for b in page.boxes if not b.behind and not b.part]
    beyond = {
        "left": box.x + box.w < x.min(), "right": box.x > x.max(),
        "top": box.y > y.max(), "bottom": box.y + box.h < y.min(),
    }  # fmt: skip
    assert beyond[loc] and not faults(page)


def test_a_place_in_the_plot_is_no_place_here() -> None:
    for loc in ("upper right", (0.5, 0.5)):
        with pytest.raises(InputError, match=r"has no axes, so .* 'right' and 'lines'"):
            draw().legend(loc)


SCANS = pd.DataFrame(
    {"id": [1, 1, 2, 2, 3, 3], "week": [1, 2] * 3}
    | {"best": ["CR", "PR", "SD", "PD", "SD", "PR"]}
)


def test_a_category_that_nobody_has_is_not_there() -> None:
    plot = sankey(SCANS, "best", id="id", x="week")
    assert not {"NE", "Missing"} & set(texts(plot._layout_of()))
    assert plot.numbers.query("part == 'bar' and visit == '1'")["from"].tolist() == [
        "CR", "PR", "SD", "PD"]  # fmt: skip
    # A name in levels= is always in the legend.
    named = {"best": ["CR", "PR", "SD", "PD", "NE"]}
    plot = sankey(SCANS, "best", id="id", x="week", levels=named)
    assert "NE" in texts(plot._layout_of(), "legend")


def test_the_legend_has_a_title_if_the_column_has_a_label() -> None:
    assert "state" not in texts(draw()._layout_of())
    plot = draw(labels={"state": "Laboratory result"})
    for one in (plot, plot.legend("bottom"), draw(by="arm", labels={"state": "A"})):
        page = one._layout_of()
        assert {"Laboratory result", "A"} & set(texts(page, "legend"))
        assert not faults(page)


# ---- the methods


def test_the_methods_change_what_they_name() -> None:
    plot = draw().group("Low", color="#123456").bands(alpha=0.2)
    svg = plot._bytes("svg").decode()
    assert svg.count("#123456") > 3
    assert svg.count("opacity: 0.2") == len(shapes(plot, "bands"))
    hidden = draw().group("Missing", visible=False)
    assert "Missing" not in texts(hidden._layout_of())
    assert not [m for m in hidden._layout_of().marks if m.group == "Missing"]
    page = draw().replace_text({"Week 4": "Month 1", "Low": "Below"})._layout_of()
    assert {"Month 1", "Below"} <= set(texts(page))
    one = draw(by="arm").data_labels(panel="Drug", color="red")._layout_of()
    colors = {(t.panel, t.font.color) for t in one.texts if t.part == "data_labels"}
    assert ("Drug", "red") in colors and ("Placebo", "red") not in colors


def test_a_number_on_a_dark_bar_is_white() -> None:
    page = draw().group("Low", color="black")._layout_of()
    assert {t.font.color for t in page.texts if t.part == "data_labels"} >= {"#FFFFFF"}


# ---- it can be read, whatever the data are


@pytest.mark.parametrize("groups", [1, 2, 4, 12])
def test_many_groups_and_long_names_can_be_read(groups: int) -> None:
    states = [f"Category {i} with a very long name of its own" for i in range(7)]
    weeks = [f"Visit number {i} after the start" for i in range(5)]
    data = pd.DataFrame({w: RNG.choice(states, 300) for w in weeks})
    data["arm"] = [f"Group {i % groups} with a long name of it" for i in range(300)]
    plots = [
        sankey(data, weeks, one_row_per_subject=True, by="arm" if groups > 1 else None),
        sankey(data, weeks[:2], one_row_per_subject=True, by="arm"),
        sankey(data.head(1), weeks, one_row_per_subject=True),
    ]
    for plot in plots:
        assert not faults(plot._layout_of())
        assert not faults(plot.font(fontsize=5)._layout_of())
    assert not faults(plots[1].layout(width=3.5)._layout_of())
    assert not faults(plots[1].font(fontsize=12)._layout_of())


@pytest.mark.parametrize("scale", [1, 3, 50, 1000])
def test_small_and_large_numbers_can_be_read(scale: int) -> None:
    data = pd.DataFrame({"a": ["x"] * scale + ["y"], "b": ["x"] * scale + ["z"]})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for plot in (
            sankey(data, ["a", "b"], one_row_per_subject=True),
            sankey(data, ["a", "b"], one_row_per_subject=True).font(fontsize=12),
        ):
            page = plot._layout_of()
            assert not faults(page)
            assert {str(scale), "1"} <= set(texts(page, "data_labels"))


def test_without_any_value_it_says_so() -> None:
    data = pd.DataFrame({"a": [None, None], "b": [None, None]}, dtype=object)
    plot = sankey(data, ["a", "b"], one_row_per_subject=True)
    assert texts(plot._layout_of()) == ["No values"]
    assert plot.alt == "Categories from visit to visit. No values"


TWICE = {**LEVELS, "week": {"A": ["Baseline", "Week 4"], "B": "Week 12"}}


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"value": None}, "name the variable with the category"),
        ({"x": None}, "when was state measured.*x="),
        ({"value": ["state", "week"]}, "x=: has no meaning"),
        ({"value": ["state"], "x": None}, "2 to 8 variables"),
        ({"value": ["state", "state"], "x": None}, "listed twice"),
        ({"value": "stat"}, "Did you mean 'state'"),
        ({"levels": {**LEVELS, "state": ["Low", "High"]}}, "also holds 'Normal'"),
        ({"levels": {"week": ["Baseline"]}}, "1 value"),
        ({"levels": TWICE}, "has two values at A"),
        ({"id": None, "subject_data": None}, "say who a row is"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_what_does_not_fit_the_figure_stops_with_help() -> None:
    many = pd.DataFrame({"a": [f"v{i}" for i in range(12)], "b": "x"})
    with pytest.raises(InputError, match="12 values"):
        sankey(many, ["a", "b"], one_row_per_subject=True)
    with pytest.raises(InputError, match="Did you mean 'Low'"):
        draw().group("Lo", color="red")
    with pytest.raises(InputError, match="height="):
        draw().layout(height=1.2)._layout_of()
    with pytest.raises(InputError, match="width="):
        draw().layout(width=1.2)._layout_of()
    with pytest.raises(InputError, match="no axes"):
        draw().y_axis(label="n")
