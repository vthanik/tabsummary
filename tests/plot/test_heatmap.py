"""Heat map: each cell against pandas, and every number readable on its color."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
from odd import LONG, made, read
from reading import check_readable
from reference import HOME, expected, same

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

ARMS = ["Placebo", "Low dose", "High dose"]
LABS = read("plot_labs")
PEOPLE = read("plot_people")
SUBJECTS = ts.subject_data(PEOPLE, id="id", by="group", levels={"group": ARMS})


def cells(ax) -> dict[tuple[int, int], tuple[str, str]]:
    """Text and color of each cell, by row and column."""
    out = {}
    for box in ax.patches:
        assert isinstance(box, Rectangle)
        middle = np.floor(np.array(box.get_center()))
        out[int(middle[1]), int(middle[0])] = ["", box.get_facecolor()]
    for text in ax.texts:
        x, y = text.get_position()
        out[int(y), int(x)][0] = text.get_text().replace("\N{MINUS SIGN}", "-")
    return out


def light(color) -> float:
    parts = np.array(to_rgb(color))
    parts = np.where(parts <= 0.04045, parts / 12.92, ((parts + 0.055) / 1.055) ** 2.4)
    return float(parts @ [0.2126, 0.7152, 0.0722])


def check_contrast(ax) -> None:
    for text in ax.texts:
        x, y = text.get_position()
        under = [b for b in ax.patches if b.get_x() < x < b.get_x() + 1]
        box = next(b for b in under if b.get_y() < y < b.get_y() + 1)
        a, b = light(box.get_facecolor()), light(text.get_color())
        least = 3.5 if b > a else 6
        assert (max(a, b) + 0.05) / (min(a, b) + 0.05) >= least


@pytest.mark.parametrize("stat", ["mean", "median"])
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_values(stat: str, engine: str) -> None:
    data = LABS[LABS["week"] > 0]
    table = data if engine == "pandas" else pl.from_pandas(data)
    plot = SUBJECTS.plot.heatmap(
        table, "change", rows="week", columns="test", stat=stat
    )
    want = data.pivot_table(index="week", columns="test", values="change", aggfunc=stat)
    seen = cells(plot.axes)
    assert len(seen) == want.size
    for (i, j), (text, _) in seen.items():
        assert float(text) == pytest.approx(want.iloc[i, j], abs=0.0051)
    have = plot.numbers if engine == "pandas" else plot.numbers.to_pandas()
    np.testing.assert_allclose(have["value"], want.to_numpy().ravel())
    count = data.pivot_table(index="week", columns="test", values="change")
    assert have["n"].sum() == data["change"].notna().sum() and len(count) == len(want)
    check_contrast(plot.axes)
    check_readable(plot)


def test_groups_are_the_columns_and_panels() -> None:
    data = LABS[LABS["week"].isin([2, 8])]
    plot = SUBJECTS.plot.heatmap(data, "change", rows="week", panels="test", total=True)
    for ax, (_, one) in zip(plot.axes, data.groupby("test"), strict=True):
        want = one.pivot_table(index="week", columns="group", values="change")[ARMS]
        want["Total"] = one.groupby("week")["change"].mean()
        have = np.array([float(cells(ax)[i, j][0]) for i, j in np.ndindex(2, 4)])
        np.testing.assert_allclose(have, want.to_numpy().ravel(), atol=0.051)
    check_readable(plot)


def test_percents_of_subjects() -> None:
    events = read("plot_effects")
    plot = SUBJECTS.plot.heatmap(events, "class", at_least=3)
    size = PEOPLE.groupby("group").size()[ARMS]
    want = events.groupby(["class", "group"])["id"].nunique().unstack(fill_value=0)
    want = want[(want >= 3).any(axis=1)][ARMS]
    have = plot.numbers.pivot(index="row", columns="column", values="value")
    np.testing.assert_allclose(have.loc[want.index, ARMS], 100 * want / size)
    names = [t.get_text() for t in plot.axes.get_xticklabels()]
    assert names == [f"{a}\n(n = {size[a]})" for a in ARMS]
    # The most frequent stands on top.
    total = want.loc[[t.get_text().replace("\n", " ") for t in _side(plot.axes)]]
    assert total.sum(axis=1).is_monotonic_decreasing
    check_contrast(plot.axes)
    check_readable(plot)


def _side(ax):
    return ax.get_yticklabels()


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlations(method: str) -> None:
    rng = np.random.default_rng(1)
    data = pd.DataFrame(rng.normal(size=(40, 4)), columns=list("abcd"))
    data["b"] += data["a"]
    data["c"] -= 2 * data["a"]
    data.loc[3, "a"] = np.nan
    plot = ts.plot.heatmap(data, list("abcd"), method=method)
    want = data.corr(method).to_numpy()
    seen = cells(plot.axes)
    assert set(seen) == {(i, j) for i in range(4) for j in range(i + 1)}
    for (i, j), (text, _) in seen.items():
        assert text == f"{want[i, j]:.2f}"
    assert "39 to 40 pairs of values per cell" in plot.notes[0]
    check_contrast(plot.axes)


MEN = pd.read_csv(HOME / "sas/examples/corr_fitness/data.csv")
P = ["p_value", "conf_low", "conf_high"]


def test_correlations_have_a_p_value_and_an_interval_as_in_r() -> None:
    names = [*MEN.columns]
    drawn = ts.plot.heatmap(MEN, names).numbers.set_index(["column", "row"])
    assert [*drawn.columns] == ["panel", "value", "n", *P]
    for i, one in enumerate(names):
        assert drawn.loc[(one, one), P].isna().all()
        for two in names[i + 1 :]:
            want = expected("fuller", f"correlation {one} {two}")
            for name, number in want.items():
                same(drawn.loc[(one, two), name], number, f"{one} {two} {name}")


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlations_have_the_p_value_that_sas_printed(method: str) -> None:
    printed = pd.read_csv(HOME / "sas/examples/corr_fitness/expected.csv")
    printed = printed.set_index("element")["value"]
    drawn = ts.plot.heatmap(MEN, ["weight", "oxygen", "runtime"], method=method)
    drawn = drawn.numbers.set_index(["column", "row"])
    pairs = [("weight", "oxygen"), ("weight", "runtime"), ("oxygen", "runtime")]
    for one, two in pairs:
        want, p = printed[f"{method} {one} {two} p"], drawn.loc[(one, two), "p_value"]
        assert p < 0.0001 if want == "<.0001" else f"{p:.4f}" == want
        found = ts.stat.correlation(MEN[one], MEN[two], method)
        for name in ("conf_low", "conf_high"):
            assert drawn.loc[(one, two), name] == pytest.approx(getattr(found, name))


def test_only_correlations_have_a_p_value() -> None:
    drawn = ts.plot.heatmap(LABS, "change", rows="week", columns="test").numbers
    assert [*drawn.columns] == ["panel", "row", "column", "value", "n"]


def test_colors_follow_the_numbers() -> None:
    data = pd.DataFrame({"r": list("abcde"), "v": [-4.0, -1, 0, 2, 4], "c": 1})
    ax = ts.plot.heatmap(data, "v", rows="r", columns="c").axes
    found = [np.array(cells(ax)[i, 0][1][:3]) for i in range(5)]
    red_minus_blue = [c[0] - c[2] for c in found]
    assert red_minus_blue == sorted(red_minus_blue)
    assert red_minus_blue[2] == pytest.approx(0)
    same = ts.plot.heatmap(data, "v", rows="r", columns="c", limits=(-2, 2)).axes
    assert cells(same)[3, 0][1] == cells(same)[4, 0][1]


def test_empty_cells_and_notes() -> None:
    data = pd.DataFrame(
        {"id": [1, 1, 2], "r": ["a", "a", "b"], "c": ["x", "x", "y"], "v": [1, 3, None]}
    )
    plot = ts.plot.heatmap(data, "v", rows="r", columns="c", id="id")
    seen = cells(plot.axes)
    assert [seen[k][0] for k in ((0, 0), (0, 1), (1, 0), (1, 1))] == [
        "2.00",
        "",
        "",
        "",
    ]
    assert plot.notes == (
        "Cells = mean of v.",
        "Excluded: 1 subject with missing v.",
        "Some subjects have more than one value in a cell. All values are included.",
        "Empty cell = no value.",
    )


def test_pages() -> None:
    data = pd.DataFrame({"r": range(95), "v": np.arange(95.0)})
    plot = ts.plot.heatmap(data, "v", rows="r", per_page=40)
    assert [len(p.axes[0].patches) for p in plot.pages] == [40, 40, 15]
    check_readable(plot)


@pytest.mark.parametrize("columns", [1, 8, 40])
def test_many_columns_and_long_names(columns: int) -> None:
    many = [(f"Row {i} {LONG}", f"Visit {j}", i * j * 1.5) for i in range(5)
            for j in range(columns)]  # fmt: skip
    data = pd.DataFrame(many, columns=["r", "c", "v"])
    plot = ts.plot.heatmap(data, "v", rows="r", columns="c")
    check_readable(plot)
    hidden = any("too narrow" in t for t in plot.notes)
    assert hidden == (columns == 40)
    small = ts.plot.heatmap(data, "v", rows="r", columns="c", size=(7, 4))
    check_readable(small)


def test_odd_data() -> None:
    check_readable(ts.plot.heatmap(made(0), "y", rows="arm"))
    check_readable(ts.plot.heatmap(made(1), "x", rows="arm"))
    check_readable(ts.plot.heatmap(made(1), ["x", "y"]))
    with (
        pytest.warns(SummaryWarning),
        pytest.raises(InputError, match="no rows are left"),
    ):
        ts.plot.heatmap(made(4), "y", rows="arm", where={"arm": "Nobody"})


def test_errors_say_what_to_write() -> None:
    data = made(6)
    with pytest.raises(InputError, match="needs rows="):
        ts.plot.heatmap(data, "y", columns="arm")
    with pytest.raises(InputError, match="two or more different columns"):
        ts.plot.heatmap(data, ["x"])
    with pytest.raises(InputError, match="limits=: write two numbers"):
        ts.plot.heatmap(data, "y", rows="arm", limits=(5, 1))
    with pytest.raises(InputError, match="out_of=: give the table"):
        ts.plot.heatmap(pd.DataFrame({"id": [1, 1], "e": "A"}), "e", id="id")


@pytest.mark.parametrize(
    ("value", "more", "say"),
    [
        ("y", {"rows": "arm", "sort": "alphabet"}, "sort= is for percents"),
        ("y", {"rows": "arm", "at_least": 2}, "at_least= is for percents"),
        ("y", {"rows": "arm", "method": "kendall"}, "method= needs a list"),
        ("arm", {"stat": "median"}, "stat= needs rows="),
        ("arm", {"method": "pearson"}, "method= needs a list"),
        (["x", "y"], {"stat": "mean"}, "Leave stat= out"),
        (["x", "y"], {"rows": "arm"}, "Leave rows= out"),
        (["x", "y"], {"columns": "arm"}, "Leave columns= out"),
        (["x", "y"], {"sort": "alphabet"}, "Leave sort= out"),
        (["x", "y"], {"at_least": 2}, "Leave at_least= out"),
    ],
)
def test_a_word_of_another_kind_is_an_error(value, more: dict, say: str) -> None:
    with pytest.raises(InputError, match=say):
        ts.plot.heatmap(made(6), value, id="id", **more)


def test_notes_have_the_words_of_the_figure() -> None:
    labels = {"y": "Change from Start"}
    plot = ts.plot.heatmap(made(30), "y", rows="arm", id="id", labels=labels)
    assert "Cells = mean of change from start." in plot.notes
    events = pd.DataFrame({"id": [1, 1, 2], "term": ["Cough", "Cough", "Rash"]})
    plot = ts.plot.heatmap(events, "term", id="id", out_of=pd.DataFrame({"id": [1, 2]}))
    assert plot.notes == ("Cells = percentage of subjects.",)


def test_numbers_on_dark_cells_are_white() -> None:
    data = pd.DataFrame({"row": list("abcde"), "y": [0.0, 20, 40, 60, 100]})
    plot = ts.plot.heatmap(data, "y", rows="row", limits=(0, 100))
    colors = {t.get_text(): t.get_color() for t in plot.axes.texts}
    assert colors == {
        "0": "#000000", "20": "#000000", "40": "#000000", "60": "#FFFFFF",
        "100": "#FFFFFF",
    }  # fmt: skip


def test_percents_in_panels_are_those_of_the_subjects_there() -> None:
    events = read("plot_effects")
    everything = events.merge(PEOPLE[["id", "sex"]], on="id")
    plot = SUBJECTS.plot.heatmap(events, "class", at_least="25%", panels="sex")
    size = PEOPLE.groupby(["sex", "group"]).size()
    have = plot.numbers.set_index(["panel", "row", "column"])
    rows = plot.numbers["row"].unique()
    frequent = have["value"].groupby(level=[0, 1]).max().unstack(0)
    # Some class is frequent in one panel only. It has its numbers in the other too.
    assert (frequent.min(axis=1) < 25).any() and (frequent.max(axis=1) >= 25).all()
    count = everything.groupby(["sex", "class", "group"])["id"].nunique()
    for sex, row, arm in have.index:
        n = count.get((sex, row, arm), 0)
        assert have.loc[(sex, row, arm), "n"] == n
        want = 100 * n / size[sex, arm]
        assert have.loc[(sex, row, arm), "value"] == pytest.approx(want)
    assert len(have) == 2 * len(rows) * len(ARMS)
    for ax, sex in zip(plot.pages[0].axes, ["F", "M"], strict=True):
        assert ax.get_title(loc="left") == sex
        heads = [t.get_text() for t in ax.get_xticklabels()]
        assert heads == [f"{a}\n(n = {size[sex, a]})" for a in ARMS]
    check_readable(plot)


def test_an_event_that_nobody_had_in_a_panel_is_0() -> None:
    people = pd.DataFrame(
        {"id": range(8), "sex": list("FFFFMMMM"), "arm": ["A", "A", "B", "B"] * 2}
    )
    events = pd.DataFrame({"id": [0, 2, 4], "what": ["x", "x", "y"]})
    said = {"id": "id", "by": "arm", "out_of": people, "panels": "sex"}
    plot = ts.plot.heatmap(events, "what", **said)
    have = plot.numbers.set_index(["panel", "row", "column"])["value"]
    assert have["F", "y", "A"] == have["M", "x", "B"] == 0
    assert have["F", "x", "A"] == have["M", "y", "A"] == 50
    # Without a subject there is no percent.
    only = people[(people["sex"] == "F") | (people["arm"] == "A")]
    plot = ts.plot.heatmap(events, "what", **{**said, "out_of": only})
    have = plot.numbers.set_index(["panel", "row", "column"])["value"]
    assert np.isnan(have["M", "y", "B"]) and have["M", "x", "A"] == 0
