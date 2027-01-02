"""The matrix of plots: which two columns stand where, and their correlations."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, plain, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.stat.numbers import correlation

RNG = np.random.default_rng(1)
N = 40
DATA = pd.DataFrame({"id": range(N), "arm": ["A", "B"] * (N // 2)})
DATA["alt"] = np.exp(RNG.normal(3, 0.4, N))
DATA["ast"] = DATA["alt"] * np.exp(RNG.normal(0, 0.2, N))
DATA["alp"] = np.exp(RNG.normal(4, 0.3, N))
DATA["bili"] = np.exp(RNG.normal(2, 0.5, N))
DATA.loc[[0, 1], "ast"] = np.nan
DATA.loc[3, ["alt", "ast", "alp"]] = np.nan
FOUR = ["alt", "ast", "alp", "bili"]


def draw(data: Any = DATA, columns: Any = FOUR, **more: Any) -> Any:
    return ts.plot.pairs(data, columns, **{"id": "id", **more})


def plots(plot: Any) -> dict[tuple[int, int], Any]:
    """The plots by row and column."""
    return {(p.row, p.column): p for p in plot._layout_of().plots}


def marks(plot: Any, part: str) -> list[Any]:
    return [m for m in plot.marks if m.part == part]


def points(plot: Any) -> np.ndarray:
    some = [
        (x, y) for m in marks(plot, "points") for x, y in zip(m.x, m.y, strict=True)
    ]
    return np.unique(np.array(some).round(9), axis=0)


def text(plot: Any, panel: str, statistic: str, group: str = "All") -> str:
    r = plot.results
    here = (r["panel"] == panel) & (r["statistic"] == statistic) & (r["group"] == group)
    return str(r.loc[here, "text"].item())


# ---- what stands where


def test_each_two_columns_have_their_place() -> None:
    found = plots(draw())
    assert {*found} == {(i, j) for i in range(4) for j in range(4)}
    for (i, j), one in found.items():
        assert bool(marks(one, "points")) == (j < i)
        assert bool(marks(one, "bars")) == (i == j)
        if j < i:
            two = DATA[[FOUR[j], FOUR[i]]].dropna().to_numpy()
            assert np.allclose(points(one), np.unique(two.round(9), axis=0))


def test_all_in_a_row_and_in_a_column_have_one_axis() -> None:
    found = plots(draw())
    for (i, j), one in found.items():
        if j <= i:
            assert one.x.scale == found[j, j].x.scale
            assert one.left == found[3, j].left and one.wide == found[3, j].wide
        if j < i:
            assert one.y.scale == found[i, 0].y.scale


def test_only_the_outer_plots_name_the_axes() -> None:
    page = draw()._layout_of()
    names = [t for t in page.texts if t.part == "axis_labels"]
    left = [plain(t.line) for t in names if t.rotation]
    below = [plain(t.line) for t in names if not t.rotation]
    assert sorted(left) == sorted(below) == sorted(FOUR)


@pytest.mark.parametrize("by", [None, "arm"])
def test_a_histogram_counts_all_values_of_its_column(by: str | None) -> None:
    plot = draw(by=by)
    for i, name in enumerate(FOUR):
        bars = [
            (left, right, high - low)
            for m in marks(plots(plot)[i, i], "bars")
            for left, right, low, high in zip(m.x, m.x2, m.y, m.y2, strict=True)
        ]
        values = DATA.loc[DATA["id"] != 3, name].dropna()
        assert sum(n for *_, n in bars) == len(values)
        edges = sorted({e for left, right, _ in bars for e in (left, right)})
        for left, right in pairwise(edges):
            many = sum(n for a, b, n in bars if a == left and b == right)
            assert many == ((values >= left) & (values < right)).sum()


# ---- the correlations


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_the_correlation_is_the_one_of_the_statistics(method: str) -> None:
    plot = draw(correlation=method, by="arm")
    for i in range(4):
        for j in range(i):
            here = f"{FOUR[j]} and {FOUR[i]}"
            for arm in ("All", "A", "B"):
                rows = DATA if arm == "All" else DATA[DATA["arm"] == arm]
                two = rows.loc[rows["id"] != 3, [FOUR[j], FOUR[i]]].dropna()
                r = correlation(two[FOUR[j]], two[FOUR[i]], method)
                minus = f"{r.estimate:.2f}"
                assert text(plot, here, "r", arm).replace("\u2212", "-") == minus
                assert text(plot, here, "n", arm) == str(len(two))
                value = plot.results.query(
                    "panel == @here and group == @arm and statistic == 'p-value'"
                )["value"].item()
                assert value == pytest.approx(r.p_value)
    assert any(f"{method.capitalize()} correlation" in n for n in plot.notes)


def test_the_correlations_stand_in_the_upper_plots() -> None:
    plot = draw()
    page = plot._layout_of()
    for i in range(4):
        for j in range(i):
            box = plots(plot)[j, i]
            here = [
                plain(t.line) for t in page.texts if t.part == "add_stats"
                and box.left <= t.x <= box.left + box.wide
                and box.bottom <= t.y <= box.bottom + box.high
            ]  # fmt: skip
            panel = f"{FOUR[j]} and {FOUR[i]}"
            assert here == ["r", text(plot, panel, "r"), "n", text(plot, panel, "n")]


def test_the_statistics_of_the_groups_stand_there_if_they_have_room() -> None:
    three = draw(columns=FOUR[:3], by="arm")
    assert texts(three._layout_of(), "add_stats").count("A") == 3
    small = draw(by="arm").layout(width=3.5)
    assert "A" not in texts(small._layout_of(), "add_stats")
    assert any("They are in .results." in n for n in small.notes)


def test_another_choice_of_statistics_and_none() -> None:
    plot = draw().add_stats("r", "r ci", "p-value")
    shown = texts(plot._layout_of(), "add_stats")
    assert shown.count("95% CI") == shown.count("p-value") == 6 and "n" not in shown
    assert not texts(draw().add_stats(visible=False)._layout_of(), "add_stats")


@pytest.mark.parametrize("which", [True, ["alt", "ast"]])
def test_log_axes_use_the_logarithms(which: Any) -> None:
    data = DATA.assign(ast=DATA["ast"].where(DATA["id"] != 5, 4000.0))
    plot = draw(data, log=which)
    one = plots(plot)[1, 0]
    assert one.x.scale.log and one.y.scale.log
    assert plots(plot)[3, 0].y.scale.log == (which is True)
    two = data.loc[data["id"] != 3, ["alt", "ast"]].dropna()
    r, raw = (v.corr().iloc[0, 1] for v in (np.log(two), two))
    assert text(plot, "alt and ast", "r") == f"{r:.2f}" != f"{raw:.2f}"
    assert any("from the base 10 logarithms" in n for n in plot.notes)
    assert faults(plot._layout_of()) == []


def test_a_value_without_a_place_on_a_log_axis_is_told() -> None:
    plot = draw(DATA.assign(alt=DATA["alt"].where(DATA["id"] != 5, 0.0)), log=["alt"])
    assert any("1 with alt of 0 or less" in n for n in plot.notes)
    assert 5 not in {*plot.numbers["subject"]}


# ---- groups, labels, sizes


def test_groups_and_labels() -> None:
    names = {"alt": "ALT (U/L)", "ast": "AST (U/L)", "bili": "Bilirubin (umol/L)"}
    plot = draw(columns=names, by="arm")
    page = plot._layout_of()
    assert {"ALT (U/L)", "A", "B"} <= {*texts(page)}
    assert {*plot.numbers["group"]} == {"A", "B"}
    assert any("1 with fewer than two values" in n for n in plot.notes)
    assert faults(page) == []


@pytest.mark.parametrize("count", [3, 8])
def test_from_three_to_eight_columns_can_be_read(count: int) -> None:
    data = DATA.assign(**{f"more {i}": DATA["alt"] * (i + 1) for i in range(4)})
    names = [*FOUR, "more 0", "more 1", "more 2", "more 3"][:count]
    page = draw(data, names, by="arm")._layout_of()
    assert faults(page) == [] and len(page.plots) == count**2


ODD = {
    "narrow": lambda: draw(by="arm").layout(width=3.5),
    "small letters": lambda: draw(by="arm").font(fontsize=5),
    "large letters": lambda: draw(by="arm").font(fontsize=12),
    "twelve groups": lambda: draw(DATA.assign(arm=DATA["id"] % 12), by="arm"),
    "one group": lambda: draw(DATA.assign(arm="A"), by="arm"),
    "long names": lambda: draw(
        columns={
            n: f"{n.upper()}, a laboratory test with a very long name (U/L)"
            for n in FOUR
        }
    ),
    "one row": lambda: draw(DATA.iloc[[5]]),
    "negative": lambda: draw(DATA.assign(alt=-DATA["alt"], ast=DATA["ast"] - 20)),
}


@pytest.mark.parametrize("name", ODD)
def test_nothing_is_cut_or_covered(name: str) -> None:
    assert faults(ODD[name]()._layout_of()) == []


def test_equal_values_have_no_correlation() -> None:
    plot = draw(DATA.assign(alt=7.0))
    assert text(plot, "alt and ast", "r") == "NE"
    assert text(plot, "ast and alp", "r") != "NE"
    assert faults(plot._layout_of()) == []


def test_nobody_is_left() -> None:
    plot = draw(DATA.assign(ast=np.nan, alp=np.nan, bili=np.nan))
    assert "No values" in {*texts(plot._layout_of())}


def test_polars_gives_the_same_picture() -> None:
    a, b = draw(by="arm"), draw(pl.from_pandas(DATA), by="arm")
    assert isinstance(b.numbers, pl.DataFrame)
    assert a._layout_of().texts == b._layout_of().texts
    assert a.numbers["x"].tolist() == b.numbers["x"].to_list()


def test_from_subject_data() -> None:
    people = ts.subject_data(DATA, id="id", by="arm")
    plot = people.plot.pairs(FOUR)
    assert plot.numbers.equals(draw(by="arm").numbers)


# ---- the methods and what does not fit


def test_an_axis_is_changed_by_the_name_of_its_column() -> None:
    plot = draw().x_axis(limits=(0, 100), panel="alt").y_axis(ticks=[60], panel="alp")
    found = plots(plot)
    assert {found[i, 0].x.scale.high for i in range(4)} == {100}
    assert found[2, 0].y.texts == ["60"] and len(found[3, 0].y.texts) > 1


def test_a_line_belongs_to_the_plots_of_its_column() -> None:
    plot = draw().add_refline(y=60, panel="alp", label="Limit")
    page = plot._layout_of()
    assert texts(page).count("Limit") == 2 and faults(page) == []


@pytest.mark.parametrize("which", ["x_axis", "y_axis"])
def test_an_axis_without_the_name_of_its_column(which: str) -> None:
    with pytest.raises(InputError, match="panel='alt'"):
        getattr(draw(), which)(limits=(0, 100))


def test_the_statistics_have_their_place() -> None:
    with pytest.raises(InputError, match="plots of their own"):
        draw().add_stats(loc="upper left")._layout_of()


@pytest.mark.parametrize(
    ("columns", "more", "says"),
    [
        (["alt", "ast"], {}, "use ts.plot.scatter"),
        ("alt", {}, "name 3 to 8 variables"),
        (None, {}, "name 3 to 8 variables"),
        (["alt", "ast", "alt"], {}, "a variable is listed twice"),
        (["alt", "ast", "agee"], {}, "agee"),
        (["alt", "ast", "arm"], {}, "arm"),
        (FOUR, {"correlation": "r"}, "correlation"),
        (FOUR, {"log": ["ALT"]}, "log"),
        ({"alt": "A", "ast": "A", "alp": "B"}, {}, "the same label"),
    ],
)
def test_what_does_not_fit(columns: Any, more: dict[str, Any], says: str) -> None:
    with pytest.raises(InputError, match=says):
        ts.plot.pairs(DATA, columns, **more)


def test_without_groups_all_belong_to_one() -> None:
    assert {*draw().numbers["group"]} == {"All"} == {*draw().results["group"]}
