"""Categories from visit to visit: every bar and band against a cross table."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.patches import PathPatch, Rectangle
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot.sankey import sankey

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
    words = {"id": "id", "out_of": PEOPLE, "time": "week", "levels": LEVELS, **more}
    return sankey(data, value, **words)


def table(a: str, b: str, data: pd.DataFrame = WIDE) -> dict[tuple[str, str], int]:
    found = data.fillna("Missing").groupby([a, b]).size()
    return {k: int(v) for k, v in found.items()}


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_bars_and_bands_are_as_high_as_the_counts(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    ax = draw(data=turn(LONG), out_of=turn(PEOPLE)).axes
    bars = [p for p in ax.patches if isinstance(p, Rectangle)]
    places = sorted({round(p.get_x(), 3) for p in bars})
    assert len(places) == 3
    one = sum(p.get_height() for p in bars) / 360  # the height of one subject
    where: dict[tuple[int, str], Any] = {}
    for i, (week, x) in enumerate(zip(WEEKS, places, strict=True)):
        own = [p for p in bars if round(p.get_x(), 3) == x]
        own.sort(key=lambda p: -p.get_y())
        want = WIDE[week].fillna("Missing").value_counts()
        here = [n for n in [*STATES, "Missing"] if n in want]
        got = [round(p.get_height() / one, 6) for p in own]
        assert got == [want[n] for n in here]
        where |= {(i, n): p for n, p in zip(here, own, strict=True)}

    def touched(i: int, low: float, high: float) -> str:
        """The bar at which this end of a band stands."""
        (found,) = [
            n
            for (at, n), p in where.items()
            if at == i
            and p.get_y() - 1e-6 <= low
            and high <= p.get_y() + p.get_height() + 1e-6
        ]
        return found

    seen: list[dict[tuple[str, str], int]] = [{}, {}]
    ends_at: dict[tuple[int, str, str], list[tuple[float, float]]] = {}
    for band in ax.patches:
        if not isinstance(band, PathPatch):
            continue
        v = band.get_path().vertices
        i = 0 if v[0][0] < places[1] else 1
        assert v[3][0] == pytest.approx(places[i + 1], abs=0.01)
        high = v[0][1] - v[7][1]
        assert high == pytest.approx(v[3][1] - v[4][1])
        ends = (touched(i, v[7][1], v[0][1]), touched(i + 1, v[4][1], v[3][1]))
        ends_at.setdefault((i, ends[0], "out"), []).append((v[7][1], v[0][1]))
        ends_at.setdefault((i + 1, ends[1], "in"), []).append((v[4][1], v[3][1]))
        seen[i][ends] = round(high / one)
    assert seen == [table("Baseline", "Week 4"), table("Week 4", "Week 12")]
    # At each bar the bands stand one below the other, from its top to its end.
    for (i, name, _), own in ends_at.items():
        bar = where[i, name]
        edges = [bar.get_y(), *(e for band in sorted(own) for e in band)]
        edges.append(bar.get_y() + bar.get_height())
        assert edges[::2] == pytest.approx(edges[1::2])


def test_the_bands_fill_each_bar() -> None:
    frame = draw().frame
    bars, bands = frame[frame["part"] == "bar"], frame[frame["part"] == "band"]
    size = dict(bars.set_index(["visit", "from"])["subjects"])
    for sides in (["visit", "from"], ["next_visit", "to"]):
        for place, count in bands.groupby(sides)["subjects"].sum().items():
            assert size[place] == count
    assert set(bars.groupby("visit")["subjects"].sum()) == {120}


def test_a_list_of_columns_is_the_same_figure() -> None:
    plot = sankey(WIDE, WEEKS, levels={"Baseline": STATES}, id="id")
    assert plot.alt == draw().alt
    # Without levels= severity has its own order.
    data = pd.DataFrame(
        {"a": ["Mild", "Severe", "Mild"], "b": ["Moderate", "Life threatening", None]}
    )
    names = list(dict.fromkeys(sankey(data, ["a", "b"]).frame["from"]))
    assert names == ["Mild", "Moderate", "Severe", "Life threatening", "Missing"]


def test_groups_side_by_side() -> None:
    plot = draw(by="arm")
    drug = WIDE[WIDE["arm"] == "Drug"]
    rows = plot.frame.query("part == 'band' and group == 'Drug' and subjects > 0")
    rows = rows[rows["visit"] == "Baseline"][["from", "to", "subjects"]]
    got = {(a, b): n for a, b, n in rows.itertuples(index=False)}
    assert got == table("Baseline", "Week 4", drug)
    assert f"Drug (N = {len(drug)})" in words(plot.figure)
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    again = subjects.plot.sankey(LONG, "state", time="week", levels=LEVELS)
    assert again.alt == plot.alt


def test_bands_without_a_number_are_counted() -> None:
    plot = draw()
    drawn = [p for p in plot.axes.patches if isinstance(p, PathPatch | Rectangle)]
    numbers = [t for t in plot.axes.texts if t.get_text().isdigit()]
    thin = len(drawn) - len(numbers)
    assert thin > 0
    assert any(n.startswith(f"{thin} band") for n in plot.notes)


@pytest.mark.parametrize("groups", [1, 2, 4, 8])
def test_many_groups_and_long_names_can_be_read(groups: int) -> None:
    states = [f"Category {i} with a very long name of its own" for i in range(7)]
    weeks = [f"Visit number {i} after the start" for i in range(5)]
    data = pd.DataFrame({w: RNG.choice(states, 300) for w in weeks})
    data["arm"] = [f"Group {i % groups} with a long name of it" for i in range(300)]
    check_readable(sankey(data, weeks, by="arm" if groups > 1 else None))
    check_readable(sankey(data, weeks[:2], by="arm"))
    check_readable(sankey(data.head(1), weeks))


TWICE = {**LEVELS, "week": {"A": ["Baseline", "Week 4"], "B": "Week 12"}}


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"value": None}, "name the column with the category"),
        ({"time": None}, "when was state measured"),
        ({"value": ["state", "week"]}, "time=: has no meaning"),
        ({"value": ["state"], "time": None}, "2 to 8 columns"),
        ({"value": "stat"}, "Did you mean 'state'"),
        ({"levels": {**LEVELS, "state": ["Low", "High"]}}, "also holds 'Normal'"),
        ({"levels": {"week": ["Baseline"]}}, "1 value"),
        ({"levels": TWICE}, "has two values at A"),
        ({"colors": {"Lo": "red"}}, "Did you mean 'Low'"),
        ({"size": (7, 1.2)}, "needs a height of"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)
    many = pd.DataFrame({"a": [f"v{i}" for i in range(12)], "b": "x"})
    with pytest.raises(InputError, match="12 values"):
        sankey(many, ["a", "b"])


SCANS = pd.DataFrame(
    {"id": [1, 1, 2, 2, 3, 3], "week": [1, 2] * 3}
    | {"best": ["CR", "PR", "SD", "PD", "SD", "PR"]}
)


def test_a_category_that_nobody_has_is_not_there() -> None:
    plot = sankey(SCANS, "best", id="id", time="week")
    assert not {"NE", "Missing"} & set(words(plot.figure))
    assert plot.numbers.query("part == 'bar' and visit == '1'")["from"].tolist() == [
        "CR", "PR", "SD", "PD"]  # fmt: skip
    # A color for all five is no mistake, and a name in levels= always stands there.
    sankey(SCANS, "best", id="id", time="week", colors={"NE": "#dddddd"})
    named = {"best": ["CR", "PR", "SD", "PD", "NE"]}
    plot = sankey(SCANS, "best", id="id", time="week", levels=named)
    assert "NE" in words(plot.figure)


def test_the_legend_has_a_title_if_the_column_has_a_label() -> None:
    ask = {"id": "id", "time": "week"}
    assert "best" not in words(sankey(SCANS, "best", **ask).figure)
    plot = sankey(SCANS, "best", labels={"best": "Response"}, **ask)
    assert "Response" in words(plot.figure)
    check_readable(plot)
