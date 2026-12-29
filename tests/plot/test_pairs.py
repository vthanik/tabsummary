"""The triangle of scatter plots: which pair stands where, and its correlation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, drawn, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.stat.numbers import correlation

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


def draw(**more: Any) -> Any:
    return ts.plot.pairs(DATA, FOUR, **{"id": "id", **more})


def dots(ax: Any) -> list[tuple[float, float]]:
    return sorted((float(x), float(y)) for m in ax.lines
                  for x, y in zip(*m.get_data(), strict=True))  # fmt: skip


def test_each_pair_has_its_place_in_the_triangle() -> None:
    page = draw().pages[0]
    drawn(page)
    assert len(page.axes) == 6
    places = {}
    for ax in page.axes:
        box = ax.get_position()
        places[round(box.x0, 2), round(box.y1, 2)] = ax
    lefts, tops = (sorted({p[i] for p in places}) for i in (0, 1))
    assert len(lefts) == len(tops) == 3
    for (left, top), ax in places.items():
        column, row = lefts.index(left), 2 - tops.index(top)
        assert column <= row
        two = DATA[[FOUR[column], FOUR[row + 1]]].dropna()
        assert np.allclose(dots(ax), sorted(map(tuple, two.to_numpy())))


def test_only_the_outer_plots_name_the_axes() -> None:
    page = draw().pages[0]
    below = [ax.get_xlabel() for ax in page.axes if ax.get_xlabel()]
    left = [ax.get_ylabel() for ax in page.axes if ax.get_ylabel()]
    assert below == ["alt", "ast", "alp"] and left == ["ast", "alp", "bili"]


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_the_correlation_is_the_one_of_the_statistics(method: str) -> None:
    titles = [ax.get_title(loc="left") for ax in draw(correlation=method).pages[0].axes]
    pairs = [(i, j) for i in range(1, 4) for j in range(i)]
    for title, (i, j) in zip(titles, pairs, strict=True):
        two = DATA[[FOUR[j], FOUR[i]]].dropna()
        r = correlation(two[FOUR[j]], two[FOUR[i]], method).estimate
        assert title == f"r = {r:.2f}, n = {len(two)}".replace("-", "\u2212")
    page = draw(correlation=False).pages[0]
    assert not any(ax.get_title(loc="left") for ax in page.axes)


def test_log_axes_use_the_logarithms() -> None:
    data = DATA.assign(ast=DATA["ast"].where(DATA["id"] != 5, 4000.0))
    plot = ts.plot.pairs(data, FOUR, id="id", scale="log")
    ax = plot.pages[0].axes[0]
    assert ax.get_xscale() == ax.get_yscale() == "log"
    two = data[["alt", "ast"]].dropna()
    r, raw = (f"r = {v.corr().iloc[0, 1]:.2f}" for v in (np.log(two), two))
    assert ax.get_title(loc="left").startswith(r) and r != raw
    assert any("of the logarithms" in n for n in plot.notes)
    check_readable(plot)


def test_groups_and_labels() -> None:
    names = {"alt": "ALT (U/L)", "ast": "AST (U/L)", "bili": "Bilirubin (umol/L)"}
    plot = ts.plot.pairs(DATA, names, id="id", by="arm")
    shown = words(plot.pages[0])
    assert {"ALT (U/L)", "A (n = 20)", "B (n = 19)"} <= {*shown}
    assert set(plot.frame["group"]) == {"A", "B"}
    assert any("1 " in n and "fewer than two values" in n for n in plot.notes)
    check_readable(plot)


@pytest.mark.parametrize("count", [3, 8])
def test_from_three_to_eight_columns_can_be_read(count: int) -> None:
    data = DATA.assign(**{f"more {i}": DATA["alt"] * (i + 1) for i in range(4)})
    names = [*FOUR, "more 0", "more 1", "more 2", "more 3"][:count]
    check_readable(ts.plot.pairs(data, names, id="id", by="arm"))


def test_from_subject_data() -> None:
    people = ts.subject_data(DATA, id="id", by="arm")
    assert len(people.plot.pairs(FOUR).pages[0].axes) == 6


@pytest.mark.parametrize(
    ("columns", "more", "says"),
    [
        (["alt", "ast"], {}, "use ts.plot.scatter"),
        ("alt", {}, "name 3 to 8 columns"),
        (["alt", "ast", "alt"], {}, "a column is there twice"),
        (["alt", "ast", "agee"], {}, "agee"),
        (["alt", "ast", "arm"], {}, "arm"),
        (["alt", "id", "ast"], {"scale": "log"}, "a log axis has no place"),
        (FOUR, {"correlation": "r"}, "correlation"),
    ],
)
def test_what_does_not_fit(columns: Any, more: dict[str, Any], says: str) -> None:
    with pytest.raises(InputError, match=says):
        ts.plot.pairs(DATA, columns, **more)
